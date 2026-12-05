"""Three invented users for the ranking evaluation.

`relevant` lists the companies each persona should hear about. I wrote these labels from the persona's goals
and the companies' products before running the ranking, and haven't changed them after seeing results.
"""

STUDENT = {
    "name": "Kavya Menon", "email": "kavya@example.com",
    "answers": {"target_roles": ["SDE internship"], "target_sectors": ["ai", "devtools"], "stages": ["early"],
                "city": "Bengaluru", "headline": "final-year CS student at IIT Madras",
                "interests": ["badminton", "travel"]},
    "facts": [
        {"kind": "education", "value": "IIT Madras", "excerpt": "IIT Madras, B.Tech CSE, 2022 - 2026", "origin": "cv"},
        {"kind": "project", "value": "PaperPal", "origin": "cv",
         "excerpt": "PaperPal - RAG chatbot over research papers with LangChain and an open LLM"},
        {"kind": "project", "value": "VoiceDiary", "origin": "cv",
         "excerpt": "VoiceDiary - speech-to-text journaling app using Whisper"},
        {"kind": "skill", "value": "Python", "origin": "cv"},
        {"kind": "skill", "value": "React", "origin": "cv"},
        {"kind": "skill", "value": "FastAPI", "origin": "cv"},
    ],
    "relevant": {"sarvam", "bolna", "clueso", "codeparrot", "truefoundry", "drdroid"},
}

BACKEND = {
    "name": "Arjun Shetty", "email": "arjun@example.com",
    "answers": {"target_roles": ["backend engineer"], "target_sectors": ["devtools", "saas"],
                "stages": ["early", "growth"], "city": "Bengaluru", "headline": "", "interests": ["cycling"]},
    "facts": [
        {"kind": "education", "value": "NIT Trichy", "excerpt": "NIT Trichy, B.Tech, 2016 - 2020", "origin": "cv"},
        {"kind": "employer", "value": "Shadowfax", "excerpt": "Shadowfax | Backend Engineer | 2020 - 2022",
         "origin": "cv"},
        {"kind": "employer", "value": "Microsoft", "excerpt": "Microsoft | Software Engineer | 2022 - Present",
         "origin": "cv"},
        {"kind": "project", "value": "kube-cost", "origin": "cv",
         "excerpt": "kube-cost - Kubernetes cost dashboard with OpenTelemetry metrics and Grafana"},
        {"kind": "skill", "value": "Kubernetes", "origin": "cv"},
        {"kind": "skill", "value": "Go", "origin": "cv"},
        {"kind": "skill", "value": "Prometheus", "origin": "cv"},
    ],
    "relevant": {"signoz", "truefoundry", "drdroid", "appsmith"},
}

GENERALIST = {
    "name": "Riya Kapoor", "email": "riya@example.com",
    "answers": {"target_roles": ["full-stack internship"], "target_sectors": ["fintech", "saas"],
                "stages": ["growth"], "city": "Mumbai", "headline": "", "interests": ["music", "philosophy"]},
    "facts": [
        {"kind": "education", "value": "IIT Delhi", "excerpt": "IIT Delhi, B.Tech Mathematics and Computing",
         "origin": "cv"},
        {"kind": "project", "value": "SplitUPI", "origin": "cv",
         "excerpt": "SplitUPI - group expense app that settles debts with UPI payment links"},
        {"kind": "skill", "value": "React", "origin": "cv"},
        {"kind": "skill", "value": "TypeScript", "origin": "cv"},
    ],
    "relevant": {"cashfree", "decentro", "appsmith", "clueso"},
}

PERSONAS = {"student": STUDENT, "backend": BACKEND, "generalist": GENERALIST}


def payload(persona: dict) -> dict:
    return {k: v for k, v in persona.items() if k != "relevant"}
