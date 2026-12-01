"""Evaluation dataset: a fictional sample profile + 20 labeled jobs.
`expected` is the manually assigned fit band for THIS profile (priority>=85, recommended>=70, normal>=50, low<50).
JD text is synthesized from the gold fields (see jd_text) - replace/extend with real postings over time."""
from app.schemas.profile import Education, Experience, Preferences, ProfileData, Project

PROFILE = ProfileData(
    name="Sample Candidate", summary="Full stack and AI engineer with 3.5 years of experience building web apps and RAG systems.",
    skills=["Python", "FastAPI", "React", "Next.js", "TypeScript", "AWS", "RAG", "LangChain", "PostgreSQL", "Docker", "REST APIs"],
    experience_years=3.5,
    experience=[
        Experience(company="Acme Software", title="Software Engineer", start="2022", end="present", highlights=[
            "Built and maintained REST APIs with FastAPI and PostgreSQL serving internal tools",
            "Developed React and Next.js dashboards with TypeScript",
            "Deployed containerized services with Docker on AWS",
        ]),
        Experience(company="Beta Labs", title="Junior Developer", start="2021", end="2022", highlights=[
            "Implemented backend features in Python and wrote automated tests"]),
    ],
    projects=[
        Project(name="StudyBuddy", description="Learning assistant using retrieval augmented generation: PDF parsing, chunking, embeddings, "
                "semantic retrieval and LLM answers built with LangChain and FastAPI.", skills=["RAG", "LangChain", "Python", "FastAPI"]),
        Project(name="TaskFlow", description="Full stack task manager with Next.js frontend and PostgreSQL, deployed on AWS.",
                skills=["Next.js", "React", "PostgreSQL", "AWS"]),
    ],
    education=[Education(institution="Sample University", degree="B.E. Computer Science", year="2021")],
)
PREFS = Preferences(preferred_roles=["AI Engineer", "Full Stack Developer", "GenAI Developer"],
                    preferred_locations=["Bengaluru", "Chennai"], work_modes=["hybrid", "remote", "onsite"])

# (title, location, mode, exp_min, required, preferred, responsibilities, expected)
_J = [
    ("AI Engineer", "Bengaluru", "hybrid", 3, ["Python", "FastAPI", "RAG", "LangChain"], ["AWS", "Docker"],
     ["build RAG pipelines with embeddings", "develop REST APIs"], "priority"),
    ("Full Stack Developer", "Chennai", "hybrid", 3, ["React", "Next.js", "Python", "FastAPI", "PostgreSQL"], ["TypeScript"],
     ["build React dashboards", "develop backend APIs with PostgreSQL"], "priority"),
    ("GenAI Developer", "Remote", "remote", 2, ["Python", "LangChain", "RAG", "FastAPI"], ["Docker"],
     ["build LLM applications with retrieval", "deploy APIs"], "priority"),
    ("AI Engineer", "Bengaluru", "onsite", 4, ["Python", "RAG", "LangChain", "Kubernetes", "MLOps"], [],
     ["build RAG pipelines", "operate model deployment infrastructure"], "recommended"),
    ("Full Stack Developer", "Bengaluru", "hybrid", 5, ["React", "Node.js", "MongoDB", "AWS"], [],
     ["build React applications", "design Node.js services"], "normal"),
    ("Backend Engineer", "Mumbai", "onsite", 3, ["Python", "FastAPI", "PostgreSQL", "Docker"], [],
     ["develop backend APIs", "deploy containerized services"], "recommended"),
    ("Senior ML Engineer", "Bengaluru", "hybrid", 6, ["PyTorch", "TensorFlow", "Python", "Spark", "MLOps"], [],
     ["train deep learning models", "manage large scale data pipelines"], "low"),
    ("Java Backend Developer", "Pune", "onsite", 4, ["Java", "Spring Boot", "Kafka", "Microservices"], [],
     ["build microservices in Java"], "low"),
    ("Frontend Developer", "Bengaluru", "hybrid", 2, ["React", "TypeScript", "Next.js", "Tailwind CSS"], [],
     ["build React user interfaces"], "recommended"),
    ("DevOps Engineer", "Hyderabad", "onsite", 5, ["Kubernetes", "Terraform", "AWS", "CI/CD", "Docker"], [],
     ["manage cloud infrastructure", "automate deployment pipelines"], "low"),
    ("Data Analyst", "Chennai", "hybrid", 2, ["SQL", "Excel", "Tableau", "Power BI"], [],
     ["build business dashboards", "analyze sales data"], "low"),
    ("AI Engineer", "Remote", "remote", 3, ["Python", "RAG", "Vector Databases", "LangGraph", "AWS"], [],
     ["build retrieval systems", "orchestrate LLM workflows"], "recommended"),
    ("Staff AI Engineer", "Bengaluru", "hybrid", 8, ["Python", "LLM", "RAG", "Distributed Systems", "Kubernetes"], [],
     ["lead architecture of AI platform", "mentor engineers"], "normal"),
    ("Python Developer", "Chennai", "onsite", 2, ["Python", "Django", "REST APIs", "PostgreSQL"], [],
     ["develop Django services", "build REST APIs"], "recommended"),
    ("Marketing Manager", "Chennai", "onsite", 5, ["SEO", "Content Strategy", "Google Analytics"], [],
     ["plan marketing campaigns", "manage brand content"], "low"),
    ("AI Research Scientist", "Bengaluru", "onsite", 5, ["PyTorch", "Research", "Python", "Transformers"], [],
     ["publish research", "train novel model architectures"], "low"),
    ("Full Stack Engineer", "Remote", "remote", 3, ["TypeScript", "React", "Next.js", "AWS", "Docker"], [],
     ["build web applications end to end", "deploy services on AWS"], "priority"),
    ("LLM Application Engineer", "Remote", "remote", 2, ["Python", "LangChain", "RAG", "FastAPI", "Docker", "AWS"], [],
     ["build LLM powered applications with retrieval", "deploy APIs on AWS"], "priority"),
    ("Cloud Engineer", "Bengaluru", "hybrid", 4, ["AWS", "Terraform", "Python", "Docker", "Linux"], [],
     ["manage AWS infrastructure", "automate with Python"], "normal"),
    ("Technical Writer", "Remote", "remote", 1, ["Technical Writing", "Documentation", "Markdown"], [],
     ["write product documentation"], "low"),
]

JOBS = [dict(id=i, title=t, location=l, work_mode=m, experience_min=e, required=r, preferred=p, responsibilities=resp,
             expected=x) for i, (t, l, m, e, r, p, resp, x) in enumerate(_J)]


def jd_text(j: dict) -> str:
    s = (f"We are hiring a {j['title']} for our {j['location']} team ({j['work_mode']}). "
         f"In this role you will {' and '.join(j['responsibilities'])}. "
         f"You have {j['experience_min']}+ years of experience and strong skills in {', '.join(j['required'])}.")
    if j["preferred"]:
        s += f" Nice to have: {', '.join(j['preferred'])}."
    return s


# retrieval queries -> keywords that mark a retrieved chunk as relevant
RETRIEVAL = [
    ("experience with retrieval augmented generation", ["rag", "retrieval augmented"]),
    ("building REST APIs with FastAPI", ["fastapi"]),
    ("React and Next.js frontend work", ["react", "next.js"]),
    ("deploying on AWS with Docker", ["aws", "docker"]),
    ("PostgreSQL database experience", ["postgresql"]),
    ("LangChain LLM applications", ["langchain"]),
    ("education and degree", ["b.e.", "university"]),
    ("Python backend development and testing", ["python"]),
]
