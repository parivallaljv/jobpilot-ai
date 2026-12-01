"""Versioned prompts. Bump the version when a prompt changes (stored in ai_runs, part of cache keys)."""

PROMPT_VERSIONS = {
    "profile_extract": "v1", "job_basics": "v1", "job_requirements": "v1", "explain": "v1",
    "prep_materials": "v1", "interview_prep": "v1", "practice_eval": "v1", "intent": "v1",
    "rag_answer": "v1", "chat": "v1",
}

PROFILE_EXTRACT = (
    "Extract a structured profile from the resume text. Use ONLY information present in the text; "
    "leave fields empty rather than guessing. Skills must be short canonical names (e.g. 'FastAPI').\n\n"
    "RESUME:\n{resume_text}"
)

JOB_BASICS = (
    "From this job posting text, extract the basic fields. Use only what is stated; leave empty if unknown. "
    "work_mode must be one of onsite, hybrid, remote, or empty. Salary as annual integer in the posted currency.\n\n"
    "POSTING:\n{text}"
)

JOB_REQUIREMENTS = (
    "Extract structured requirements from this job description. Skills are short canonical names "
    "(e.g. 'FastAPI', 'AWS'). required_skills = must-have; preferred_skills = nice-to-have/bonus. "
    "responsibilities = at most 6 short phrases. experience_min = minimum years stated, else null. "
    "work_mode one of onsite/hybrid/remote or empty. Use only what is stated.\n\nJOB DESCRIPTION:\n{text}"
)

EXPLAIN = (
    "Explain a job-match result to the candidate in 3-4 plain sentences. The score and skill lists were "
    "computed by code: do not change or question them. Mention the strongest matches, the main gaps and "
    "whether the gaps look learnable. Refer ONLY to evidence in PROFILE EVIDENCE; never invent experience. "
    "Also list the gaps that look learnable.\n\nJOB: {title} at {company}\nSCORE: {score}/100 ({recommendation})\n"
    "BREAKDOWN: {breakdown}\nMATCHED: {matched}\nMISSING: {missing}\n\nPROFILE EVIDENCE:\n{evidence}"
)

PREP_MATERIALS = (
    "Write application materials for this job using ONLY the candidate evidence below. You may rephrase and "
    "prioritise existing facts; you must NOT add skills, employers, titles, degrees, tools or numbers that are "
    "not in the evidence. Do not claim the MISSING skills. In skills_claimed list every skill you mention as "
    "the candidate's own.\n\nJOB: {title} at {company}\nREQUIRED: {required}\nRESPONSIBILITIES: {responsibilities}\n"
    "MISSING SKILLS (do not claim): {missing}\nCANDIDATE: {name}; skills: {skills}\n\nEVIDENCE:\n{evidence}\n"
    "{feedback}\nProduce: tailored_summary (2-3 sentences), resume_bullets (max 8, each grounded in evidence), "
    "cover_letter (under 250 words), recruiter_message (under 80 words)."
)

INTERVIEW_PREP = (
    "Create interview preparation for this job and candidate. Questions only, no answers. Counts: "
    "10 technical, 5 resume_based (about the candidate's own projects/experience below), 5 jd_based, "
    "3 system_design, 2 scenario.\n\nJOB: {title} at {company}\nREQUIRED: {required}\n"
    "RESPONSIBILITIES: {responsibilities}\n\nCANDIDATE EVIDENCE:\n{evidence}"
)

PRACTICE_EVAL = (
    "You are a strict but fair interviewer. Evaluate the candidate's answer to the question for the role "
    "{title}. Score 0-10. Give strengths, improvements and the key points an ideal answer covers. "
    "Use the candidate's background only to judge consistency; do not invent facts.\n\n"
    "QUESTION: {question}\nANSWER: {answer}\nBACKGROUND:\n{evidence}"
)

INTENT = (
    "Classify the user's message for a job-search assistant. profile = questions about the user's own "
    "experience/skills/projects/resume; tools = anything needing job listings, applications, statistics or "
    "saving/updating records (including job-fit questions about stored jobs); general = general career advice.\n\n"
    "MESSAGE: {message}"
)

RAG_ANSWER = (
    "Answer the user's question using the retrieved profile context. Do not invent skills or experience. "
    "If the profile doesn't contain sufficient evidence, clearly say what is missing. Cite sources like [1].\n\n"
    "CONTEXT:\n{context}\n\nQUESTION: {question}"
)

CHAT_SYSTEM = (
    "You are JobPilot, a concise job-search assistant. Use the tools for job, application and profile data; "
    "never invent records. Save/update actions are confirmed by the user before they run. Keep answers short."
)
