from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from typing import Optional, List
import sqlite3
from pathlib import Path
from datetime import datetime
import re

DB_PATH = Path(__file__).with_name("careershield.db")

app = FastAPI(title="CareerShield API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SKILLS = [
    "python", "java", "javascript", "react", "node", "sql", "mysql", "mongodb",
    "html", "css", "machine learning", "data analysis", "excel", "power bi",
    "communication", "leadership", "c++", "android", "kotlin", "figma",
    "ui/ux", "fastapi", "flask", "django", "git", "aws", "azure"
]

ROLE_SKILL_MAP = {
    "Python Developer Intern": ["python", "sql", "git"],
    "Frontend Developer Intern": ["html", "css", "javascript", "react"],
    "Backend Developer Intern": ["python", "fastapi", "sql"],
    "Data Analyst Intern": ["excel", "sql", "data analysis", "power bi"],
    "Machine Learning Intern": ["python", "machine learning", "sql"],
    "UI/UX Design Intern": ["figma", "ui/ux", "communication"],
    "Android Developer Intern": ["java", "kotlin", "android"],
}

RED_FLAGS = {
    "registration fee": ("Registration fee demanded", 18),
    "security deposit": ("Security deposit requested", 18),
    "training fee": ("Training fee requested", 15),
    "pay first": ("Asks for payment before selection", 18),
    "urgent": ("Uses pressure or urgency language", 6),
    "limited seats": ("Creates artificial scarcity", 5),
    "no interview": ("No formal interview process mentioned", 10),
    "guaranteed": ("Unrealistic guarantee mentioned", 8),
    "whatsapp only": ("Informal communication only", 6),
    "send aadhar": ("Requests Aadhaar too early", 12),
    "bank details": ("Requests sensitive financial details", 12),
    "easy money": ("Unrealistic earnings language", 10),
    "earn from home": ("Vague work-from-home earning promise", 8),
}

GREEN_FLAGS = {
    "stipend": ("Stipend mentioned", 6),
    "hr round": ("Formal HR round mentioned", 6),
    "technical round": ("Technical screening mentioned", 6),
    "internshala": ("Known internship platform mentioned", 5),
    "letter of recommendation": ("Mentions letter of recommendation", 4),
    "certificate": ("Certificate mentioned", 3),
    "website": ("Company website shared", 4),
}

class AuthPayload(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str

class LoginPayload(BaseModel):
    email: EmailStr
    password: str

class AnalysisPayload(BaseModel):
    text: str
    company_name: Optional[str] = None
    website: Optional[str] = None
    hiring_count: Optional[int] = None
    company_size: Optional[str] = None

class ResumePayload(BaseModel):
    resume_text: str
    student_id: int

class StudentProfilePayload(BaseModel):
    headline: Optional[str] = ""
    about: Optional[str] = ""
    skills: Optional[str] = ""
    resume_text: Optional[str] = ""
    college: Optional[str] = ""
    phone: Optional[str] = ""

class CompanyProfilePayload(BaseModel):
    company_name: str
    website: Optional[str] = ""
    description: Optional[str] = ""
    industry: Optional[str] = ""
    size: Optional[str] = ""
    location: Optional[str] = ""

class OpportunityPayload(BaseModel):
    company_id: int
    title: str
    type: str
    description: str
    skills: str
    stipend: str
    location: str
    mode: str
    openings: int

class ApplicationPayload(BaseModel):
    opportunity_id: int
    student_id: int
    cover_note: Optional[str] = ""
    status: Optional[str] = "Applied"

class MessagePayload(BaseModel):
    application_id: int
    sender_id: int
    receiver_id: int
    sender_role: str
    message: str

class AssistantPayload(BaseModel):
    message: str
    role: str

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def query_all(sql, params=()):
    conn = get_conn()
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()

def query_one(sql, params=()):
    conn = get_conn()
    try:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def execute(sql, params=()):
    conn = get_conn()
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()

def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS student_profiles (
        user_id INTEGER PRIMARY KEY,
        headline TEXT DEFAULT '',
        about TEXT DEFAULT '',
        skills TEXT DEFAULT '',
        resume_text TEXT DEFAULT '',
        college TEXT DEFAULT '',
        phone TEXT DEFAULT '',
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS company_profiles (
        user_id INTEGER PRIMARY KEY,
        company_name TEXT DEFAULT '',
        website TEXT DEFAULT '',
        description TEXT DEFAULT '',
        industry TEXT DEFAULT '',
        size TEXT DEFAULT '',
        location TEXT DEFAULT '',
        verification_status TEXT DEFAULT 'Pending',
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS opportunities (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        type TEXT NOT NULL,
        description TEXT NOT NULL,
        skills TEXT NOT NULL,
        stipend TEXT NOT NULL,
        location TEXT NOT NULL,
        mode TEXT NOT NULL,
        openings INTEGER DEFAULT 1,
        created_at TEXT NOT NULL,
        FOREIGN KEY(company_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        opportunity_id INTEGER NOT NULL,
        student_id INTEGER NOT NULL,
        cover_note TEXT DEFAULT '',
        status TEXT DEFAULT 'Applied',
        created_at TEXT NOT NULL,
        UNIQUE(opportunity_id, student_id),
        FOREIGN KEY(opportunity_id) REFERENCES opportunities(id),
        FOREIGN KEY(student_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        application_id INTEGER NOT NULL,
        sender_id INTEGER NOT NULL,
        receiver_id INTEGER NOT NULL,
        sender_role TEXT NOT NULL,
        message TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY(application_id) REFERENCES applications(id)
    );
    """)

    conn.commit()

    student = cur.execute("SELECT * FROM users WHERE email = ?", ("student@demo.com",)).fetchone()
    if not student:
        cur.execute(
            "INSERT INTO users (name, email, password, role, created_at) VALUES (?, ?, ?, ?, ?)",
            ("Shradha Verma", "student@demo.com", "123456", "student", now_str())
        )
        student_id = cur.lastrowid
        cur.execute(
            "INSERT INTO student_profiles (user_id, headline, about, skills, resume_text, college, phone) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                student_id,
                "MCA Student | Python | Web Development",
                "Interested in secure career opportunities and practical tech projects.",
                "python, html, css, javascript, sql, communication",
                "MCA student with skills in Python, HTML, CSS, JavaScript, SQL and communication.",
                "Demo College",
                "9999999999",
            )
        )

    company = cur.execute("SELECT * FROM users WHERE email = ?", ("hr@nexora.com",)).fetchone()
    if not company:
        cur.execute(
            "INSERT INTO users (name, email, password, role, created_at) VALUES (?, ?, ?, ?, ?)",
            ("Nexora HR", "hr@nexora.com", "123456", "company", now_str())
        )
        company_id = cur.lastrowid
        cur.execute(
            "INSERT INTO company_profiles (user_id, company_name, website, description, industry, size, location, verification_status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                company_id,
                "Nexora Technologies",
                "https://www.nexora.example",
                "A product-focused software company hiring fresh talent.",
                "Software",
                "51-200",
                "Noida",
                "Verified",
            )
        )

    conn.commit()

    company_row = cur.execute("SELECT id FROM users WHERE email = ?", ("hr@nexora.com",)).fetchone()
    if company_row:
        company_id = company_row["id"]
        existing = cur.execute("SELECT COUNT(*) AS c FROM opportunities").fetchone()["c"]
        if existing == 0:
            seeds = [
                (company_id, "Python Developer Intern", "Internship", "Work on backend APIs, debugging, and Python utilities.", "python, sql, git, fastapi", "₹18,000 / month", "Noida", "Hybrid", 3),
                (company_id, "Frontend Developer Intern", "Internship", "Build responsive interfaces and dashboards for web products.", "html, css, javascript, react, figma", "₹15,000 / month", "Remote", "Remote", 2),
                (company_id, "Data Analyst Intern", "Internship", "Analyze datasets and create dashboards for business insights.", "excel, sql, power bi, data analysis", "₹20,000 / month", "Gurugram", "Onsite", 2),
                (company_id, "Backend Developer Trainee", "Job", "Entry-level backend role with mentorship and API development.", "python, fastapi, sql, communication", "₹4.5 LPA", "Delhi NCR", "Hybrid", 2),
            ]
            cur.executemany(
                "INSERT INTO opportunities (company_id, title, type, description, skills, stipend, location, mode, openings, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(*row, now_str()) for row in seeds]
            )
            conn.commit()

    conn.close()

def extract_skills(text: str):
    text_lower = text.lower()
    found = []
    for skill in SKILLS:
        if skill in text_lower:
            found.append(skill)
    return sorted(set(found))

def recommend_roles(skills: List[str]):
    scores = []
    skill_set = set(skills)
    for role, needed in ROLE_SKILL_MAP.items():
        overlap = len(skill_set.intersection(set(needed)))
        if overlap > 0:
            scores.append((overlap, role))
    scores.sort(reverse=True)
    return [role for _, role in scores[:5]]

def extract_company_name(text: str):
    patterns = [
        r"(?:company|organization|firm)\s*[:\-]\s*([A-Za-z0-9 &.,]{3,40})",
        r"(?:at|with)\s+([A-Z][A-Za-z0-9 &.,]{2,35})",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            return m.group(1).strip()
    return None

def analyze_text(payload: AnalysisPayload):
    text = (payload.text or "").lower()
    score = 72
    reasons = []
    trust_signals = []

    for key, (msg, weight) in RED_FLAGS.items():
        if key in text:
            score -= weight
            reasons.append(f"🚨 {msg}")

    for key, (msg, weight) in GREEN_FLAGS.items():
        if key in text:
            score += weight
            trust_signals.append(f"✅ {msg}")

    if len(text) < 120:
        score -= 8
        reasons.append("⚠️ Very short posting with low detail")

    if payload.website:
        score += 6
        trust_signals.append("✅ Company website shared")
    else:
        reasons.append("⚠️ Company website not provided")

    if payload.hiring_count is not None:
        if payload.hiring_count > 0:
            score += 3
            trust_signals.append(f"✅ Company reports hiring {payload.hiring_count} candidate(s)")
        else:
            reasons.append("⚠️ Hiring count unclear")

    if payload.company_size:
        trust_signals.append(f"✅ Company size shared: {payload.company_size}")

    company_name = payload.company_name or extract_company_name(payload.text) or "Unknown company"

    score = max(0, min(100, score))
    if score >= 70:
        classification = "Safe"
        recommendation = "Looks reasonably credible. Still verify before applying."
    elif score >= 40:
        classification = "Suspicious"
        recommendation = "Proceed carefully. Verify company website, contact details, and process."
    else:
        classification = "Fraudulent"
        recommendation = "Avoid applying and do not share money or sensitive documents."

    return {
        "score": score,
        "classification": classification,
        "reasons": reasons[:8] if reasons else ["✅ No major red flags detected"],
        "trust_signals": trust_signals[:6],
        "recommendation": recommendation,
        "company": {
            "name": company_name,
            "website_url": payload.website or "",
            "website_available": bool(payload.website),
            "insights": "Profile looks more reliable when website, process, and structured role details are present."
        }
    }

def assistant_reply(message: str, role: str):
    text = message.lower()
    if "fee" in text or "payment" in text:
        return "Never pay registration fees or security deposits for internships unless the company is independently verified through official channels."
    if "resume" in text:
        return "Keep your resume skill-focused. Add projects, tools, measurable impact, and apply to roles matching your strongest skills."
    if "aadhar" in text or "bank" in text:
        return "Do not share Aadhaar, bank details, or OTPs before offer verification and formal onboarding."
    if "company" in text and "verify" in text:
        return "Verify the website, domain email, hiring process, LinkedIn presence, role details, and whether the opportunity asks for money."
    if role == "company":
        return "As a company, keep postings specific: title, skills, stipend, location, openings, process, and official contact details. That improves trust."
    return "CareerShield AI can help with opportunity safety, resume guidance, and trust checks. Ask about scams, skills, or application strategy."

@app.on_event("startup")
def startup_event():
    init_db()

@app.get("/")
def root():
    return {"message": "CareerShield API running"}

@app.post("/auth/signup")
def signup(payload: AuthPayload):
    role = payload.role.lower().strip()
    if role not in ["student", "company"]:
        raise HTTPException(status_code=400, detail="Role must be student or company")
    existing = query_one("SELECT * FROM users WHERE email = ?", (payload.email,))
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user_id = execute(
        "INSERT INTO users (name, email, password, role, created_at) VALUES (?, ?, ?, ?, ?)",
        (payload.name, payload.email, payload.password, role, now_str())
    )

    if role == "student":
        execute("INSERT INTO student_profiles (user_id) VALUES (?)", (user_id,))
    else:
        execute("INSERT INTO company_profiles (user_id, company_name) VALUES (?, ?)", (user_id, payload.name))

    return {
        "id": user_id,
        "name": payload.name,
        "email": payload.email,
        "role": role,
        "token": f"demo-token-{user_id}"
    }

@app.post("/auth/login")
def login(payload: LoginPayload):
    user = query_one(
        "SELECT * FROM users WHERE email = ? AND password = ?",
        (payload.email, payload.password)
    )
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "token": f"demo-token-{user['id']}"
    }

@app.post("/analyze")
def analyze(payload: AnalysisPayload):
    return analyze_text(payload)

@app.post("/resume/analyze")
def resume_analyze(payload: ResumePayload):
    skills = extract_skills(payload.resume_text)
    roles = recommend_roles(skills)
    execute(
        "UPDATE student_profiles SET resume_text = ?, skills = ? WHERE user_id = ?",
        (payload.resume_text, ", ".join(skills), payload.student_id)
    )
    return {
        "skills": skills,
        "recommended_roles": roles if roles else ["General Software Internship"],
        "strength_summary": f"Detected {len(skills)} core skill(s) from the resume."
    }

@app.get("/profile/student/{user_id}")
def get_student_profile(user_id: int):
    user = query_one("SELECT id, name, email, role FROM users WHERE id = ? AND role = 'student'", (user_id,))
    if not user:
        raise HTTPException(status_code=404, detail="Student not found")
    profile = query_one("SELECT * FROM student_profiles WHERE user_id = ?", (user_id,)) or {}
    user["profile"] = profile
    return user

@app.put("/profile/student/{user_id}")
def update_student_profile(user_id: int, payload: StudentProfilePayload):
    execute(
        "UPDATE student_profiles SET headline = ?, about = ?, skills = ?, resume_text = ?, college = ?, phone = ? WHERE user_id = ?",
        (payload.headline or "", payload.about or "", payload.skills or "", payload.resume_text or "", payload.college or "", payload.phone or "", user_id)
    )
    return {"message": "Student profile updated"}

@app.get("/profile/company/{user_id}")
def get_company_profile(user_id: int):
    user = query_one("SELECT id, name, email, role FROM users WHERE id = ? AND role = 'company'", (user_id,))
    if not user:
        raise HTTPException(status_code=404, detail="Company not found")
    profile = query_one("SELECT * FROM company_profiles WHERE user_id = ?", (user_id,)) or {}
    user["profile"] = profile
    return user

@app.put("/profile/company/{user_id}")
def update_company_profile(user_id: int, payload: CompanyProfilePayload):
    execute(
        "UPDATE company_profiles SET company_name = ?, website = ?, description = ?, industry = ?, size = ?, location = ? WHERE user_id = ?",
        (payload.company_name, payload.website or "", payload.description or "", payload.industry or "", payload.size or "", payload.location or "", user_id)
    )
    return {"message": "Company profile updated"}

@app.post("/opportunities")
def create_opportunity(payload: OpportunityPayload):
    company = query_one("SELECT * FROM users WHERE id = ? AND role = 'company'", (payload.company_id,))
    if not company:
        raise HTTPException(status_code=400, detail="Only company users can post opportunities")
    opp_id = execute(
        "INSERT INTO opportunities (company_id, title, type, description, skills, stipend, location, mode, openings, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (payload.company_id, payload.title, payload.type, payload.description, payload.skills, payload.stipend, payload.location, payload.mode, payload.openings, now_str())
    )
    return {"message": "Opportunity posted", "id": opp_id}

@app.get("/opportunities")
def list_opportunities(skill: Optional[str] = None, keyword: Optional[str] = None):
    sql = """
    SELECT o.*, cp.company_name, cp.website, cp.verification_status
    FROM opportunities o
    LEFT JOIN company_profiles cp ON cp.user_id = o.company_id
    WHERE 1=1
    """
    params = []
    if skill:
        sql += " AND lower(o.skills) LIKE ?"
        params.append(f"%{skill.lower()}%")
    if keyword:
        sql += " AND (lower(o.title) LIKE ? OR lower(o.description) LIKE ?)"
        params.extend([f"%{keyword.lower()}%", f"%{keyword.lower()}%"])
    sql += " ORDER BY o.id DESC"
    return query_all(sql, tuple(params))

@app.get("/opportunities/recommended/{student_id}")
def recommended(student_id: int):
    prof = query_one("SELECT skills FROM student_profiles WHERE user_id = ?", (student_id,))
    if not prof or not prof.get("skills"):
        return []
    skills = [s.strip().lower() for s in prof["skills"].split(",") if s.strip()]
    results = []
    seen_ids = set()
    for skill in skills[:6]:
        rows = query_all("""
        SELECT o.*, cp.company_name, cp.website, cp.verification_status
        FROM opportunities o
        LEFT JOIN company_profiles cp ON cp.user_id = o.company_id
        WHERE lower(o.skills) LIKE ?
        ORDER BY o.id DESC
        """, (f"%{skill}%",))
        for row in rows:
            if row["id"] not in seen_ids:
                row["match_reason"] = f"Matches skill: {skill}"
                results.append(row)
                seen_ids.add(row["id"])
    return results[:8]

@app.post("/applications")
def create_application(payload: ApplicationPayload):
    opp = query_one("SELECT * FROM opportunities WHERE id = ?", (payload.opportunity_id,))
    student = query_one("SELECT * FROM users WHERE id = ? AND role = 'student'", (payload.student_id,))
    if not opp or not student:
        raise HTTPException(status_code=400, detail="Invalid student or opportunity")
    try:
        app_id = execute(
            "INSERT INTO applications (opportunity_id, student_id, cover_note, status, created_at) VALUES (?, ?, ?, ?, ?)",
            (payload.opportunity_id, payload.student_id, payload.cover_note or "", payload.status or "Applied", now_str())
        )
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Already applied to this opportunity")

    company = query_one("SELECT * FROM users WHERE id = ?", (opp["company_id"],))
    if company:
        execute(
            "INSERT INTO messages (application_id, sender_id, receiver_id, sender_role, message, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (app_id, company["id"], payload.student_id, "company", "Thanks for applying. Our HR team will review your application soon.", now_str())
        )
    return {"message": "Application submitted", "application_id": app_id}

@app.get("/applications/student/{student_id}")
def student_applications(student_id: int):
    return query_all("""
    SELECT a.*, a.student_id, o.company_id, a.opportunity_id, o.title, o.type, o.location, o.mode, cp.company_name
    FROM applications a
    JOIN opportunities o ON o.id = a.opportunity_id
    LEFT JOIN company_profiles cp ON cp.user_id = o.company_id
    WHERE a.student_id = ?
    ORDER BY a.id DESC
    """, (student_id,))

@app.get("/applications/company/{company_id}")
def company_applications(company_id: int):
    return query_all("""
    SELECT a.*, a.student_id, o.title, o.type, u.name AS student_name, u.email AS student_email
    FROM applications a
    JOIN opportunities o ON o.id = a.opportunity_id
    JOIN users u ON u.id = a.student_id
    WHERE o.company_id = ?
    ORDER BY a.id DESC
    """, (company_id,))

@app.post("/messages")
def send_message(payload: MessagePayload):
    execute(
        "INSERT INTO messages (application_id, sender_id, receiver_id, sender_role, message, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (payload.application_id, payload.sender_id, payload.receiver_id, payload.sender_role, payload.message, now_str())
    )
    return {"message": "Message sent"}

@app.get("/messages/{application_id}")
def get_messages(application_id: int):
    return query_all("SELECT * FROM messages WHERE application_id = ? ORDER BY id ASC", (application_id,))

@app.post("/assistant")
def assistant(payload: AssistantPayload):
    return {"reply": assistant_reply(payload.message, payload.role)}

@app.get("/company/opportunities/{company_id}")
def company_opportunities(company_id: int):
    return query_all("""
    SELECT o.*, cp.company_name
    FROM opportunities o
    LEFT JOIN company_profiles cp ON cp.user_id = o.company_id
    WHERE o.company_id = ?
    ORDER BY o.id DESC
    """, (company_id,))

@app.get("/stats")
def stats():
    total_opps = query_one("SELECT COUNT(*) AS c FROM opportunities")["c"]
    total_apps = query_one("SELECT COUNT(*) AS c FROM applications")["c"]
    students = query_one("SELECT COUNT(*) AS c FROM users WHERE role = 'student'")["c"]
    companies = query_one("SELECT COUNT(*) AS c FROM users WHERE role = 'company'")["c"]
    return {
        "opportunities": total_opps,
        "applications": total_apps,
        "students": students,
        "companies": companies
    }
