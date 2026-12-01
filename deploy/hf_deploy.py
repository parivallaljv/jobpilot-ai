"""Deploy the backend to a Hugging Face Docker Space (free, no card).

Usage: HF_TOKEN=... DATABASE_URL=... GOOGLE_API_KEY=... APP_PASSWORD=... \
       python deploy/hf_deploy.py [space-name]
Secrets are read from the environment and sent to the Space settings; they never touch git.
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://huggingface.co/api"
SECRET_KEYS = ["DATABASE_URL", "GOOGLE_API_KEY", "APP_PASSWORD"]
# CORS_ORIGINS is set after the frontend exists (a localhost value from .env is not deployable).


def call(token: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(
        f"{API}{path}", data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        if e.code == 409:  # already exists
            return {}
        sys.exit(f"HF API {path} failed: {e.code} {e.read().decode()[:200]}")


def load_dotenv() -> None:
    """Fill missing env vars from .env (the shell wins). Local-only values are not deployed."""
    f = ROOT / ".env"
    for line in f.read_text().splitlines() if f.exists() else []:
        k, sep, v = line.partition("=")
        if sep and k.strip() and not line.lstrip().startswith("#"):
            os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def driver_url(url: str) -> str:
    """The app uses psycopg 3; Neon hands out plain postgresql:// URLs."""
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def main() -> None:
    load_dotenv()
    os.environ["DATABASE_URL"] = driver_url(os.environ.get("DATABASE_URL", ""))
    if os.environ.get("APP_PASSWORD", "change-me").startswith("change-me") or len(os.environ["APP_PASSWORD"]) < 12:
        sys.exit("APP_PASSWORD must be a strong value (12+ chars, not the placeholder)")
    token = os.environ.get("HF_TOKEN") or sys.exit("HF_TOKEN is required")
    missing = [k for k in ("DATABASE_URL", "GOOGLE_API_KEY", "APP_PASSWORD") if not os.environ.get(k)]
    if missing:
        sys.exit(f"missing env vars: {', '.join(missing)}")
    name = sys.argv[1] if len(sys.argv) > 1 else "jobpilot-ai"
    user = call(token, "/whoami-v2")["name"]
    space = f"{user}/{name}"

    call(token, "/repos/create", {"type": "space", "name": name, "sdk": "docker", "private": False})
    values = {"ENVIRONMENT": "production", "JWT_SECRET": secrets.token_urlsafe(48),
              "SCHEDULER_ENABLED": "false"}
    values.update({k: os.environ[k] for k in SECRET_KEYS if os.environ.get(k)})
    for k, v in values.items():
        call(token, f"/spaces/{space}/secrets", {"key": k, "value": v})

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        for item in ("Dockerfile", "requirements.txt", "backend", "mcp_server"):
            src = ROOT / item
            shutil.copytree(src, out / item, ignore=shutil.ignore_patterns("__pycache__")) if src.is_dir() else shutil.copy(src, out / item)
        shutil.copy(ROOT / "deploy/hf/README.md", out / "README.md")
        git = ["git", "-c", f"http.extraHeader=Authorization: Bearer {token}"]
        run = lambda *a: subprocess.run([*git, *a], cwd=out, check=True, capture_output=True)  # noqa: E731
        run("init", "-b", "main")
        run("add", "-A")
        run("-c", "user.name=jobpilot", "-c", "user.email=deploy@jobpilot.local", "commit", "-m", "Deploy")
        run("push", "--force", f"https://huggingface.co/spaces/{space}", "main")
    print(f"Pushed. Build logs: https://huggingface.co/spaces/{space}")
    print(f"API URL: https://{user.lower()}-{name}.hf.space  (health: /health)")


if __name__ == "__main__":
    main()
