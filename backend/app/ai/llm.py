"""Central LLM access: provider config, retries, structured output, token/latency logging."""
import time
from functools import lru_cache

from pydantic import BaseModel
from sqlalchemy.orm import Session
from tenacity import retry, stop_after_attempt, wait_exponential

from app.ai.prompts import PROMPT_VERSIONS
from app.config import settings
from app.models import AIRun


@lru_cache
def get_llm(strong: bool = False, temperature: float = 0):
    from langchain_google_genai import ChatGoogleGenerativeAI

    model = settings.llm_model_strong if strong else settings.llm_model_fast
    # Optional: disable hidden reasoning on the fast model (~88% fewer output tokens on full flash models;
    # lite models reject the parameter). timeout stays under the Lambda limit so a hung call cannot bill it all.
    budget = settings.llm_fast_thinking_budget
    extra = {} if strong or budget is None else {"thinking_budget": budget}
    return ChatGoogleGenerativeAI(
        model=model, google_api_key=settings.google_api_key, temperature=temperature,
        timeout=settings.llm_timeout_s, max_retries=1, **extra,
    )


def model_name(strong: bool) -> str:
    return settings.llm_model_strong if strong else settings.llm_model_fast


def log_run(db: Session, task: str, model: str, started: float, *, usage: dict | None = None,
            job_id: str | None = None, error: str = "", result: dict | None = None) -> None:
    usage = usage or {}
    db.add(AIRun(
        task_type=task, model_name=model, prompt_version=PROMPT_VERSIONS.get(task, ""), job_id=job_id,
        input_tokens=usage.get("input_tokens", 0), output_tokens=usage.get("output_tokens", 0),
        latency_ms=int((time.perf_counter() - started) * 1000), error=error[:1000], result=result or {},
    ))
    db.commit()


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8), reraise=True)
def _invoke(chain, variables: dict):
    return chain.invoke(variables)


def run_structured(
    db: Session, task: str, prompt: str, variables: dict, schema: type[BaseModel],
    *, strong: bool = False, job_id: str | None = None,
) -> BaseModel:
    """Prompt -> validated Pydantic object. Retries, and logs an AIRun row (tokens, latency, errors)."""
    from langchain_core.prompts import ChatPromptTemplate

    chain = ChatPromptTemplate.from_template(prompt) | get_llm(strong).with_structured_output(schema, include_raw=True)
    start = time.perf_counter()
    try:
        out = _invoke(chain, variables)
        if out.get("parsing_error") or out.get("parsed") is None:
            raise ValueError(f"LLM output failed validation: {out.get('parsing_error')}")
        log_run(db, task, model_name(strong), start, usage=getattr(out["raw"], "usage_metadata", None),
                job_id=job_id, result=out["parsed"].model_dump(mode="json"))
        return out["parsed"]
    except Exception as e:
        log_run(db, task, model_name(strong), start, job_id=job_id, error=str(e))
        raise


def text_of(msg) -> str:
    """Message content as plain text (Gemini may return a list of parts)."""
    c = msg.content
    if isinstance(c, str):
        return c
    return "".join(p if isinstance(p, str) else p.get("text", "") for p in c)
