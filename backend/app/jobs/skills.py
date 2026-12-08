"""Skill vocabulary for matching resumes with job descriptions.

Each canonical skill has the spellings it is written with. Text is matched by tokens (fast: one pass per
job description), so aliases are plain lowercase words or phrases.
"""

from __future__ import annotations

import re
from functools import lru_cache

# canonical name: aliases (lowercase). The canonical name (lowercased) is always an alias too.
SKILLS: dict[str, tuple[str, ...]] = {
    # programming languages
    "Python": ("python", "python3"),
    "Java": ("java", "core java", "java 8", "java 11", "java 17"),
    "JavaScript": ("javascript", "js", "es6", "ecmascript"),
    "TypeScript": ("typescript",),
    "C++": ("c++", "cpp"),
    "C#": ("c#", "csharp"),
    "Go": ("golang",),
    "Rust": ("rust",),
    "Kotlin": ("kotlin",),
    "Swift": ("swift",),
    "Objective-C": ("objective-c", "objective c"),
    "PHP": ("php",),
    "Ruby": ("ruby",),
    "Scala": ("scala",),
    "Perl": ("perl",),
    "Dart": ("dart",),
    "MATLAB": ("matlab",),
    "Shell scripting": ("bash", "shell scripting", "shell script", "powershell", "unix shell"),
    "SQL": ("sql", "t-sql", "pl/sql", "plsql"),
    "Embedded C": ("embedded c",),
    "Verilog": ("verilog", "systemverilog"),
    "VHDL": ("vhdl",),
    "Solidity": ("solidity",),
    # web & mobile
    "HTML": ("html", "html5"),
    "CSS": ("css", "css3", "sass", "scss", "tailwind", "tailwind css"),
    "React": ("react", "react.js", "reactjs"),
    "Next.js": ("next.js", "nextjs"),
    "Angular": ("angular", "angularjs", "angular.js"),
    "Vue": ("vue", "vue.js", "vuejs", "nuxt"),
    "Redux": ("redux",),
    "Node.js": ("node.js", "nodejs"),
    "Express": ("express", "express.js", "expressjs"),
    "Django": ("django",),
    "Flask": ("flask",),
    "FastAPI": ("fastapi",),
    "Spring Boot": ("spring boot", "springboot", "spring framework", "spring mvc"),
    "Hibernate": ("hibernate",),
    ".NET": ("dotnet", "asp.net", ".net core", "dotnet core"),
    "Ruby on Rails": ("rails", "ruby on rails"),
    "Laravel": ("laravel",),
    "GraphQL": ("graphql",),
    "REST APIs": ("rest api", "rest apis", "restful", "restful apis", "api design"),
    "gRPC": ("grpc",),
    "Microservices": ("microservices", "microservice", "micro services", "microservice architecture"),
    "Android": ("android", "android sdk"),
    "iOS": ("ios",),
    "React Native": ("react native",),
    "Flutter": ("flutter",),
    # data & AI
    "Machine Learning": ("machine learning", "ml"),
    "Deep Learning": ("deep learning", "neural networks", "neural network"),
    "NLP": ("nlp", "natural language processing"),
    "Computer Vision": ("computer vision", "image processing", "opencv"),
    "Generative AI": ("generative ai", "genai", "gen ai", "llm", "llms", "large language models", "prompt engineering", "rag"),
    "TensorFlow": ("tensorflow", "keras"),
    "PyTorch": ("pytorch", "torch"),
    "scikit-learn": ("scikit-learn", "sklearn", "scikit learn"),
    "Pandas": ("pandas",),
    "NumPy": ("numpy",),
    "Data Analysis": ("data analysis", "data analytics", "data analyst"),
    "Data Visualization": ("data visualization", "data visualisation", "dashboards", "dashboarding"),
    "Statistics": ("statistics", "statistical analysis", "statistical modeling", "statistical modelling", "hypothesis testing", "a/b testing"),
    "Data Engineering": ("data engineering", "etl", "elt", "data pipelines", "data pipeline", "data warehousing", "data warehouse"),
    "Apache Spark": ("spark", "pyspark", "apache spark"),
    "Hadoop": ("hadoop", "hive", "hdfs"),
    "Kafka": ("kafka", "apache kafka"),
    "Airflow": ("airflow", "apache airflow"),
    "dbt": ("dbt",),
    "Snowflake": ("snowflake",),
    "Databricks": ("databricks",),
    "BigQuery": ("bigquery",),
    "Power BI": ("power bi", "powerbi"),
    "Tableau": ("tableau",),
    "Looker": ("looker",),
    "Excel": ("excel", "ms excel", "microsoft excel", "advanced excel", "spreadsheets", "vlookup", "pivot tables"),
    "R": ("r programming", "rstudio"),
    "SAS": ("sas",),
    "SPSS": ("spss",),
    # databases
    "MySQL": ("mysql",),
    "PostgreSQL": ("postgresql", "postgres"),
    "MongoDB": ("mongodb", "mongo"),
    "Redis": ("redis",),
    "Elasticsearch": ("elasticsearch", "elastic search", "opensearch"),
    "Cassandra": ("cassandra",),
    "DynamoDB": ("dynamodb",),
    "Oracle Database": ("oracle database", "oracle db", "oracle sql"),
    "NoSQL": ("nosql",),
    # cloud & devops
    "AWS": ("aws", "amazon web services", "ec2", "s3", "lambda", "aws lambda"),
    "Azure": ("azure", "microsoft azure"),
    "Google Cloud": ("gcp", "google cloud", "google cloud platform"),
    "Docker": ("docker", "containers", "containerization"),
    "Kubernetes": ("kubernetes", "k8s", "eks", "gke", "aks"),
    "Terraform": ("terraform", "infrastructure as code", "iac"),
    "Ansible": ("ansible",),
    "CI/CD": ("ci/cd", "cicd", "ci cd", "continuous integration", "continuous delivery", "jenkins", "github actions", "gitlab ci"),
    "Linux": ("linux", "unix"),
    "Git": ("git", "github", "gitlab", "bitbucket", "version control"),
    "Monitoring": ("prometheus", "grafana", "observability"),
    "Networking": ("networking", "tcp/ip", "dns", "routing", "switching", "ccna"),
    "Cybersecurity": ("cybersecurity", "cyber security", "information security", "infosec", "security engineering", "siem", "soc", "penetration testing", "vulnerability assessment"),
    "System Design": ("system design", "distributed systems", "scalable systems", "high availability"),
    "Data Structures & Algorithms": ("data structures", "algorithms", "dsa", "problem solving"),
    "Object-Oriented Programming": ("oop", "oops", "object oriented", "object-oriented", "object oriented programming"),
    # testing & tools
    "Testing": ("testing", "unit testing", "test automation", "automation testing", "qa", "quality assurance", "manual testing"),
    "Selenium": ("selenium",),
    "Cypress": ("cypress",),
    "JUnit": ("junit",),
    "Jira": ("jira",),
    "Agile": ("agile", "scrum", "kanban", "sprint planning"),
    # design
    "Figma": ("figma",),
    "UI/UX Design": ("ui/ux", "ux", "ui design", "ux design", "user experience", "user interface design", "interaction design", "wireframing", "prototyping", "user research"),
    "Adobe Photoshop": ("photoshop", "adobe photoshop"),
    "Adobe Illustrator": ("illustrator", "adobe illustrator"),
    "Adobe XD": ("adobe xd",),
    "Canva": ("canva",),
    "Graphic Design": ("graphic design", "visual design"),
    "Video Editing": ("video editing", "premiere pro", "after effects", "final cut"),
    # engineering
    "AutoCAD": ("autocad",),
    "SolidWorks": ("solidworks",),
    "CATIA": ("catia",),
    "ANSYS": ("ansys",),
    "Revit": ("revit",),
    "STAAD Pro": ("staad pro", "staad.pro", "staad"),
    "PLC": ("plc", "scada"),
    "Embedded Systems": ("embedded systems", "firmware", "microcontrollers", "rtos"),
    "VLSI": ("vlsi", "asic", "fpga", "rtl design"),
    "Primavera": ("primavera",),
    # business, finance, marketing, sales, HR, operations
    "Accounting": ("accounting", "bookkeeping", "accounts payable", "accounts receivable", "general ledger"),
    "Tally": ("tally", "tally erp"),
    "GST": ("gst", "goods and services tax"),
    "Taxation": ("taxation", "income tax", "direct tax", "indirect tax", "tds"),
    "Auditing": ("audit", "auditing", "internal audit", "statutory audit"),
    "Financial Analysis": ("financial analysis", "financial modelling", "financial modeling", "valuation", "fp&a", "budgeting", "forecasting"),
    "Risk Management": ("risk management", "credit risk", "market risk", "risk assessment"),
    "Compliance": ("regulatory compliance", "kyc", "aml"),
    "SAP": ("sap", "sap fico", "sap mm", "sap sd", "s/4hana"),
    "Salesforce": ("salesforce", "sfdc", "salesforce crm"),
    "CRM": ("crm", "hubspot", "zoho crm"),
    "Digital Marketing": ("digital marketing", "performance marketing", "online marketing", "growth marketing"),
    "SEO": ("seo", "search engine optimization", "search engine optimisation"),
    "SEM": ("sem", "google ads", "ppc", "paid search", "adwords"),
    "Social Media Marketing": ("social media marketing", "social media", "smm", "instagram marketing"),
    "Content Writing": ("content writing", "copywriting", "content creation", "content marketing", "technical writing", "blogging"),
    "Email Marketing": ("email marketing",),
    "Google Analytics": ("google analytics", "ga4"),
    "Market Research": ("market research", "competitive analysis", "consumer research"),
    "Brand Management": ("brand management", "branding", "brand strategy"),
    "Sales": ("b2b sales", "b2c sales", "inside sales", "field sales", "lead generation", "business development", "account management"),
    "Negotiation": ("negotiation", "negotiating"),
    "Customer Service": ("customer service", "customer support", "customer success", "client servicing"),
    "Product Management": ("product management", "product manager", "product roadmap", "product strategy", "prds"),
    "Project Management": ("project management", "program management", "pmp", "prince2", "stakeholder management"),
    "Operations": ("operations management", "process improvement", "lean", "six sigma"),
    "Supply Chain": ("supply chain", "logistics", "procurement", "inventory management", "warehouse management", "vendor management"),
    "Recruitment": ("recruitment", "recruiting", "talent acquisition"),
    "HR Operations": ("hr operations", "payroll", "onboarding", "employee relations", "hrms", "performance management"),
    "Business Analysis": ("business analysis", "business analyst", "requirements gathering", "brd"),
    "Consulting": ("consulting", "management consulting", "strategy consulting"),
    "Legal": ("legal research", "contract drafting", "litigation", "corporate law", "legal drafting"),
    "Teaching": ("teaching", "lesson planning", "curriculum development", "classroom management", "tutoring"),
    "Research": ("research and development", "r&d", "literature review", "research methodology"),
    "Clinical": ("clinical research", "patient care", "nursing", "clinical trials", "pharmacovigilance"),
    # soft skills (counted lightly: they appear in almost every description)
    "Communication": ("communication", "communication skills", "verbal communication", "written communication"),
    "Leadership": ("leadership", "team leadership", "people management", "mentoring"),
    "Teamwork": ("teamwork", "collaboration", "team player", "cross-functional"),
    "Problem Solving": ("analytical skills", "critical thinking", "problem-solving"),
}

SOFT_SKILLS = {"Communication", "Leadership", "Teamwork", "Problem Solving"}

# Canonical names that are everyday words: matched only through their specific aliases.
_GENERIC_NAMES = {"Go", "R", "Sales", "Operations", "Research", "Monitoring", "Legal", "Clinical", "Compliance", "Consulting", "Testing"}

# Words that are skills only in a list of skills ("Java, Go, C and R"), because they are also common words.
_LIST_ONLY = {"Go": "Go", "C": "C", "R": "R"}
_LIST_ONLY_RE = re.compile(r"(?:^\s*(?:[-*•]\s*)?|[,/(•|]\s*|\b(?:and|or)\s+)(Go|C|R)(?=\s*(?:[,/)|]|$|\b(?:and|or)\b))", re.MULTILINE)

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#.&-]*")  # "/" splits tokens: "docker/kubernetes", "ci/cd" -> "ci cd"


def _normalise(text: str) -> str:
    low = text.lower()
    low = re.sub(r"(?<![a-z0-9])\.net(?![a-z0-9])", " dotnet ", low)
    return low


def tokens(text: str) -> list[str]:
    out = []
    for t in _TOKEN_RE.findall(_normalise(text)):
        t = t.rstrip(".,&-")
        if t:
            out.append(t)
    return out


@lru_cache(maxsize=1)
def _alias_index() -> dict[str, str]:
    """alias (space-joined tokens) -> canonical skill."""
    index: dict[str, str] = {}
    for canon, aliases in SKILLS.items():
        names = aliases if canon in _GENERIC_NAMES else (canon.lower(), *aliases)
        for alias in names:
            key = " ".join(tokens(alias))
            if key:
                index.setdefault(key, canon)
    return index


def _ngrams(toks: list[str], n_max: int = 4) -> set[str]:
    grams: set[str] = set()
    for n in range(1, n_max + 1):
        for i in range(len(toks) - n + 1):
            grams.add(" ".join(toks[i : i + n]))
    return grams


def find_skills(text: str) -> list[str]:
    """Canonical skills mentioned in a text, in vocabulary order."""
    if not text:
        return []
    grams = _ngrams(tokens(text))
    index = _alias_index()
    found = {index[g] for g in grams if g in index}
    for m in _LIST_ONLY_RE.finditer(text):
        found.add(_LIST_ONLY[m.group(1)])
    return [s for s in SKILLS if s in found] + sorted(s for s in found if s not in SKILLS)


def canonical_skill(name: str) -> str:
    """A user's skill as the vocabulary's canonical name when it is known, else as written."""
    key = " ".join(tokens(name))
    if key in _alias_index():
        return _alias_index()[key]
    if name.strip() in _LIST_ONLY:
        return name.strip()
    return name.strip()


def mentions(text_grams: set[str], skill: str) -> bool:
    """True when a (possibly unknown) skill name appears in a text's n-grams."""
    key = " ".join(tokens(skill))
    if not key:
        return False
    if key in text_grams:
        return True
    canon = _alias_index().get(key)
    if canon:
        return any(" ".join(tokens(a)) in text_grams for a in (canon.lower(), *SKILLS.get(canon, ())))
    return False
