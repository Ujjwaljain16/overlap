"""Invented CVs in the layouts real people use, each with the facts a careful reader would take from it."""

DECORATED = """PRIYA SHARMA
priya@example.com | +91 90000 00000 | github.com/priya-example
SUMMARY
Backend engineer who likes distributed systems and building reliable services.
1. EDUCATION
National Institute of Technology Karnataka, Surathkal
B.Tech, Computer Science, 2019 – 2023
2. WORK EXPERIENCE
Zerodha
Software Engineer | 07/2023 – Present
Built order management services in Go.
Swiggy
SDE Intern | 05/2022 - 07/2022
Worked on delivery ETA models.
3. PROJECTS
RateLimiter
A distributed rate limiter in Go with Redis.
Built using consistent hashing and token buckets.
KVStore — Raft-based key value store (2022)
4. TECHNICAL SKILLS
Languages: Go, Python, SQL
Tools: Docker, Kubernetes, Redis
CERTIFICATIONS
AWS Certified Solutions Architect
ACHIEVEMENTS
Rank 120 in ICPC regionals
"""

SPACED_AND_INLINE = """Arjun Rao
E D U C A T I O N
IIIT Hyderabad — B.Tech CSE (2020-2024)
E X P E R I E N C E
Machine Learning Intern at Sarvam AI (Jan 2024 - Jun 2024)
• Trained speech recognition models
Skills: PyTorch, Transformers, CUDA
Interests: chess, trekking
"""

COMPOUND_HEADINGS = """Education & Certifications:
Bachelor of Technology, Delhi Technological University (2018–2022)
Work Experience & Internships:
Data Analyst — Paytm, Noida (Aug 2022 – Present)
Research:
FraudGNN — graph neural networks for fraud detection
Tech Stack:
Python • Spark • Airflow • dbt
Hobbies & Interests:
Photography, Football
"""

LINKEDIN_PASTE = """Experience
Product Manager
Freshworks
Mar 2021 - Present · 3 yrs
Chennai, Tamil Nadu, India
Mechanical Engineer
Larsen & Toubro
Jul 2017 - Feb 2021 · 3 yrs 8 mos
Education
Anna University
Bachelor of Engineering - BE, Mechanical Engineering
2013 - 2017
Skills
Product Management · SQL · Figma
"""

RESEARCH = """Dr. Meera Iyer
Education
Ph.D. in Computer Science, Indian Institute of Science, Bangalore, 2019–2024
M.Tech, IIT Kharagpur, 2017-2019
Publications
Efficient attention for long documents. NeurIPS 2023.
Research Experience
Research Intern, Google Research India, May 2022 – Aug 2022
Teaching
Teaching Assistant, Algorithms, IISc
Skills
JAX, PyTorch, CUDA
"""

COMPANY_FIRST = """Experience
Razorpay — Bengaluru
Senior Software Engineer
Jan 2022 – Present
- Led the payouts reconciliation service
Flipkart, Bengaluru
Software Development Engineer II (2019 - 2021)
Education
B.E. Computer Science — BITS Pilani, 2015-2019
Projects
Ledgerly: double-entry ledger library for Python
- 400 GitHub stars
Personal Interests
Running, open source
"""

# (text, expected facts that must be present, values that must NOT appear as any fact)
CASES = {
    "decorated": (DECORATED,
                  {("education", "NIT Surathkal"), ("employer", "Zerodha"), ("employer", "Swiggy"),
                   ("project", "RateLimiter"), ("project", "KVStore"), ("skill", "Go"), ("skill", "Kubernetes")},
                  {"AWS Certified Solutions Architect", "Rank 120 in ICPC regionals", "Built using consistent hashing "
                   "and token buckets", "A distributed rate limiter in Go with Redis"}),
    "spaced_inline": (SPACED_AND_INLINE,
                      {("education", "IIIT Hyderabad"), ("employer", "Sarvam AI"), ("skill", "PyTorch"),
                       ("skill", "CUDA"), ("interest", "chess"), ("interest", "trekking")},
                      set()),
    "compound": (COMPOUND_HEADINGS,
                 {("education", "Delhi Technological University"), ("employer", "Paytm"), ("project", "FraudGNN"),
                  ("skill", "Spark"), ("skill", "dbt"), ("interest", "Photography")},
                 {"Noida"}),
    "linkedin": (LINKEDIN_PASTE,
                 {("employer", "Freshworks"), ("employer", "Larsen & Toubro"), ("education", "Anna University"),
                  ("skill", "SQL"), ("skill", "Figma")},
                 {"3 yrs", "· 3 yrs", "Chennai", "Tamil Nadu"}),
    "research": (RESEARCH,
                 {("education", "IISc Bangalore"), ("education", "IIT Kharagpur"),
                  ("employer", "Google Research India"), ("skill", "JAX")},
                 {"Algorithms", "Efficient attention for long documents"}),
    "company_first": (COMPANY_FIRST,
                      {("employer", "Razorpay"), ("employer", "Flipkart"), ("education", "BITS Pilani"),
                       ("project", "Ledgerly"), ("interest", "Running")},
                      {"Bengaluru", "400 GitHub stars"}),
}
