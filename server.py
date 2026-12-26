import hashlib
import json
import os
import secrets
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "portfolio.db"
STATIC_DIR = BASE_DIR / "static"
UPLOAD_DIR = STATIC_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "smriti2026")
ALLOWED_SECTIONS = ("projects", "journey", "wins", "participated", "school", "certificates")
DEFAULT_THEME = "bright"
ALLOWED_THEMES = ("bright", "peach", "lavender", "sage")
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_UPLOAD_BYTES = 8 * 1024 * 1024

app = FastAPI(title="Smriti Singh — Portfolio & Admin Studio", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def hash_pw(password: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    has_tbl = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='profile'"
    ).fetchone()
    if not has_tbl:
        init_db_on_conn(conn)
    return conn


def init_db_on_conn(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS admin_auth (
            id INTEGER PRIMARY KEY CHECK(id = 1),
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS profile (
            id INTEGER PRIMARY KEY CHECK(id = 1),
            name TEXT NOT NULL,
            greeting TEXT NOT NULL,
            headline TEXT NOT NULL,
            bio TEXT NOT NULL,
            location TEXT NOT NULL,
            college TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            show_phone INTEGER DEFAULT 0,
            linkedin TEXT NOT NULL,
            github TEXT NOT NULL,
            hackerrank TEXT NOT NULL,
            leetcode TEXT NOT NULL,
            photo_url TEXT NOT NULL,
            resume_url TEXT NOT NULL,
            theme TEXT NOT NULL,
            skills_json TEXT NOT NULL,
            certs_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            section TEXT NOT NULL,
            title TEXT NOT NULL,
            subtitle TEXT DEFAULT '',
            badge TEXT DEFAULT '',
            date_label TEXT DEFAULT '',
            description TEXT DEFAULT '',
            image_url TEXT DEFAULT '',
            live_url TEXT DEFAULT '',
            code_url TEXT DEFAULT '',
            tags_json TEXT DEFAULT '[]',
            sort_order INTEGER DEFAULT 0,
            updated_at TEXT NOT NULL
        );
        """
    )

    if cur.execute("SELECT COUNT(*) FROM admin_auth").fetchone()[0] == 0:
        salt = secrets.token_hex(8)
        cur.execute(
            "INSERT INTO admin_auth (id, password_hash, salt, updated_at) VALUES (1, ?, ?, ?)",
            (hash_pw(DEFAULT_ADMIN_PASSWORD, salt), salt, now_iso()),
        )

    if cur.execute("SELECT COUNT(*) FROM profile").fetchone()[0] == 0:
        skills = [
            "JavaScript", "HTML", "CSS", "Python", "C", "Java",
            "AI Prompt Engineering", "MySQL", "PHP",
            "DSA & OOP", "Machine Learning", "AI Agents", "OpenCV", "MediaPipe",
            "Computer Vision", "Arduino", "Raspberry Pi", "ESP32-CAM", "IoT",
            "GitHub", "VS Code", "Netlify", "Render", "SEO",
            "Leadership", "Team Management", "Problem Solving", "Public Speaking",
            "Communication", "Content Creation", "Adaptability", "Debate", "Sports",
        ]
        certs = [
            "NCC 'C' Certificate (Grade 'A') — 2024",
            "Gold Medalist: Maths & English Olympiads — 2024",
            "Bharat Certificate — 2026",
            "Tata — GenAI Data Analytics — 2026",
            "NASA Space Apps Challenge",
            "AI Training Workshop — 2026",
            "1st Position — Project Expo",
            "Avishkar Participation Certificate",
            "3rd Position — Lenovo LEAP Challenge 2026",
            "Arduino, IoT & Raspberry Pi — 2026",
        ]
        cur.execute(
            """INSERT INTO profile (
                id, name, greeting, headline, bio, location, college, email, phone, show_phone,
                linkedin, github, hackerrank, leetcode, photo_url, resume_url, theme,
                skills_json, certs_json, updated_at
            ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, 'bright', ?, ?, ?)""",
            (
                "Smriti Singh",
                "Full Stack Developer · Ashbourne Intelligence | Founder · UPMARK",
                "B.Tech CSE (AI) Student at SSIPMT, Raipur (2025–2029) · NCC Cadet ('C', Grade 'A') · 3× Hackathon Winner · HackerRank 5★",
                "B.Tech student in Computer Science & Engineering (AI) at SSIPMT, Raipur (75%) and NCC Cadet ('C' Certificate, Grade 'A') with practical experience in Full Stack Development, DSA, Computer Vision, Robotics, and Embedded Systems. 3× Hackathon Winner (2026), 9+ Hackathon Team Lead, and HackerRank 5★ (Java, Python, C, Problem Solving).",
                "Raipur, Chhattisgarh, India",
                "SSIPMT, Raipur (2025–2029 · 75%)",
                "singhsmriti82371@gmail.com",
                "",
                "https://www.linkedin.com/in/smriti-singh06",
                "https://github.com/smritisingh-dev",
                "https://www.hackerrank.com/profile/singhsmriti82371",
                "https://leetcode.com/u/Smriti_Singh_",
                "/static/images/smriti-portrait.jpg",
                "/static/Smriti_Singh_Resume.pdf",
                json.dumps(skills),
                json.dumps(certs),
                now_iso(),
            ),
        )

    if cur.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0:
        ts = now_iso()
        seed_items = [
            # 1. PROJECTS (Things I've Built)
            ("projects", "SkillLens AI", "Career Match & Interview Prep", "Software", "2026",
             "Standalone career matching app with resume PDF upload, What-If Skill Simulator, application tracker, cover note builder, and mock interview practice.",
             "/static/images/skilllens.png", "https://skilllens-ai-0qq6.onrender.com",
             "https://github.com/smritisingh-dev/SkillLens-AI",
             ["Python", "JavaScript", "HTML", "CSS", "AI Prompt Engineering"], 0),
            ("projects", "GoldenMinute AI", "Emergency Crash Response", "Software", "2026",
             "Road-crash detection with 3 separate role portals (Patient, Medical, Admin), offline vector map, escrow payout lock, and ICU readiness matching.",
             "/static/images/goldenminute-dash.jpg", "https://goldenminute-ai-7b4v.onrender.com",
             "https://github.com/smritisingh-dev/GoldenMinuteAI",
             ["Python", "JavaScript", "HTML", "CSS", "Offline Map"], 1),
            ("projects", "CYBERNEXUS X", "Cyber Patrolling & Intelligence", "Software", "2026",
             "Agentic AI investigation workspace with interactive intelligence graph, SHA-256 tamper-evident vault, and draft Section 79(3)(b) notice exports.",
             "/static/images/cybernexus-dash.jpg", "https://cybernexus-x-jv8z.onrender.com",
             "https://github.com/smritisingh-dev/CYBERNEXUS-X",
             ["Python", "JavaScript", "AI Prompt Engineering", "AI Agents"], 2),
            ("projects", "EARTHNEX AI", "Earth System Intelligence", "Software", "2026",
             "Interactive climate & hazard dashboard combining live NASA/USGS events, AQI telemetry, mineral deposits, and river pollution pathways.",
             "/static/images/earthnex-dash.png", "https://earthnex-ai.onrender.com",
             "https://github.com/smritisingh-dev/EARTHNEX-AI",
             ["Python", "JavaScript", "HTML", "CSS", "NASA Data"], 3),
            ("projects", "Bridge AI", "Quad-Accessibility Emergency PWA", "Software", "2026",
             "Inclusive emergency dispatch app designed for blind, deaf, non-verbal, and motor-impaired users with gestures, captions & live real-time alerts.",
             "/static/images/lifebridge-dash.jpg", "https://bridge-ai-dvvy.onrender.com",
             "https://github.com/smritisingh-dev/Bridge-AI",
             ["Python", "JavaScript", "HTML", "CSS", "PWA", "MediaPipe"], 4),
            ("projects", "Smart Page Scanner", "IoT Automated Book Scanner", "Hardware", "2026",
             "Automated page-turning and capture prototype built using Arduino Uno, IR obstacle sensor, servo motor, ESP32-CAM, and Python web receiver.",
             "/static/images/scanner-real.jpg", "",
             "https://github.com/smritisingh-dev/Smart-Page-Scanner",
             ["Python", "C", "Arduino Uno", "ESP32-CAM", "IR Sensor", "IoT"], 5),
            ("projects", "FACENOVA AI (Software)", "Face Liveness & Tracking · Software", "Software", "2026",
             "Real-time multi-face detection, tracking, and facial-challenge verification (blink, smile, head turn) powered by OpenCV & MediaPipe.",
             "/static/images/facenova-dash.png", "",
             "",
             ["Python", "OpenCV", "MediaPipe", "AI Prompt Engineering"], 6),
            ("projects", "Smart AI Alarm Clock (Software)", "DSA + AI + Vision Wake-Up · Software", "Software", "2026",
             "Student-friendly smart alarm clock using Basic DSA (Insertion Sort, Binary Search, Hash Map, Queue, Stack), AI difficulty scoring, Gemini LLM coach, and OpenCV + MediaPipe pose verification (Hands Up, Arm Raises, Squats) to stop the alarm.",
             "/static/images/alarm-dash.png",
             "https://render.com/deploy?repo=https://github.com/smritisingh-dev/smart-ai-alarm-clock",
             "https://github.com/smritisingh-dev/smart-ai-alarm-clock",
             ["Python", "Basic DSA", "AI", "LLM", "OpenCV", "MediaPipe", "Streamlit"], 7),
            ("projects", "Robot Shudhtam (Hardware)", "Autonomous Robotics Project · Hardware", "Hardware", "2026",
             "Smart robotics project focused on automated cleaning, hygiene, and sensor-driven navigation.",
             "/static/images/shudhtam-real.jpg", "", "",
             ["Robotics", "Arduino", "IoT", "Sensors"], 8),
            ("projects", "Agnisen (Hardware)", "Safety & Emergency Tech · Hardware", "Hardware", "2026",
             "Automated safety and sensing robotics prototype with embedded controls built on C, Arduino IDE, and ESP32.",
             "/static/images/agnisen-real.jpg", "", "",
             ["C", "Arduino", "ESP32-CAM", "Robotics"], 9),
            ("projects", "TerraTrend AI", "Environmental Trend Analysis", "Software", "2026",
             "Computer Vision and AI-powered environmental monitoring and trend analysis web application.",
             "/static/images/terratrend-dash.png", "", "",
             ["Python", "Computer Vision", "HTML", "CSS", "JavaScript"], 10),
            ("projects", "Smart Waste Segregation Robot", "Automated Waste-Sorting Robot", "Hardware", "2026",
             "Automated waste-sorting robot engineered with moisture, metal, IR & ultrasonic sensors and servo motors.",
             "/static/images/scanner.jpg", "", "",
             ["C", "Arduino", "ESP32-CAM", "IoT", "Robotics"], 11),
            ("projects", "GCC Education Website", "Responsive Web Portal", "Software", "2026",
             "Responsive educational web portal with integrated enquiry form and MySQL database backend.",
             "/static/images/gcc-dash.jpg", "", "",
             ["HTML", "CSS", "JavaScript", "MySQL"], 12),

            # 2. HACKATHON WINS & ACHIEVEMENTS
            ("wins", "SSIPMT Project Expo", "1st Position Winner", "1st Place", "2026",
             "Won 1st position competing across engineering student teams with a live working hardware & software showcase.",
             "/static/images/win_projectexpo.jpg", "", "", ["Winner", "Project Expo", "SSIPMT"], 1),
            ("wins", "Lenovo LEAP Challenge 2026", "Innovation Challenge", "3rd Place", "2026",
             "Secured podium finish (3rd position) presenting an innovative real-world tech solution at the Lenovo LEAP Challenge.",
             "/static/images/win_lenovo.jpg", "", "", ["Podium", "Lenovo LEAP", "Innovation"], 2),
            ("wins", "CGIT Technical Competition", "Technical Winner", "Winner", "2026",
             "Winner in technical competition demonstrating strong problem solving, coding, and live prototype presentation.",
             "/static/images/win_cgit.jpg", "", "", ["Winner", "CGIT", "Tech"], 3),
            ("wins", "IIIT HackOSoul", "Shortlisted Top 50 / 642", "Top 50", "2026",
             "Selected among the top 50 finalist teams out of 642 national applications at IIIT HackOSoul.",
             "/static/images/win_hackosol.jpg", "", "", ["Finalist", "IIIT", "Top 8%"], 4),
            ("wins", "Smart India Hackathon", "Internal Round Qualified", "Qualified", "2026",
             "Led team through the SIH college internal round with an architecture-backed, live demo prototype.",
             "/static/images/desk.jpg", "", "", ["SIH", "Team Lead"], 5),
            ("wins", "NCC Cadet — 'C' Certificate (Grade 'A')", "National Cadet Corps", "Grade 'A'", "2024",
             "Earned NCC 'C' Certificate with Grade 'A', demonstrating leadership, discipline, and teamwork.",
             "/static/images/win_ncc.jpg", "", "", ["NCC", "Grade A", "Leadership"], 6),
            ("wins", "HackerRank 5 Star", "Java, Python, C & Problem Solving", "5 Star", "2026",
             "Achieved 5-Star rating on HackerRank across Java, Python, C, and Problem Solving.",
             "/static/images/win_hackerrank.jpg", "", "", ["HackerRank", "5★", "Problem Solving"], 7),
            ("wins", "Gold Medalist — Maths & English Olympiads", "Academic Olympiad Winner", "Gold Medal", "2024",
             "Awarded Gold Medals in both Mathematics and English Olympiads.",
             "/static/images/win_olympiad.jpg", "", "", ["Gold Medal", "Olympiad"], 8),

            # 3. HACKATHONS PARTICIPATED
            ("participated", "Smart India Hackathon (SIH)", "National Level", "Qualified", "2026",
             "Led problem statement analysis, full-stack architecture, and live prototype pitching.",
             "/static/images/hackathon.jpg", "", "", ["National", "Team Lead"], 1),
            ("participated", "NASA Space Apps Challenge", "Global Hackathon", "Participant", "2026",
             "Explored open Earth & space datasets to build climate-aware data visualization concepts.",
             "/static/images/earthnex.jpg", "", "", ["NASA", "Open Data"], 2),
            ("participated", "IIT Bhilai Merge / Alpha", "IIT Hackathon", "Participant", "2026",
             "Collaborated under tight deadlines on AI-powered software engineering solutions.",
             "/static/images/desk.jpg", "", "", ["IIT Bhilai", "AI"], 3),
            ("participated", "IIIT HackOSoul", "642 Teams Applied", "Top 50", "2026",
             "Competed against 642 teams nationwide and earned a spot in the top 50 finalist round.",
             "/static/images/hackathon.jpg", "", "", ["IIIT", "Top 50"], 4),
            ("participated", "CSVTU Hack Paradise", "University Hackathon", "Participant", "2026",
             "Rapid prototyping and team pitching at the state university innovation hackathon.",
             "/static/images/award.jpg", "", "", ["CSVTU", "Prototype"], 5),
            ("participated", "CGIT Octocode & LEAP", "Inter-College Tech Events", "Winner", "2026",
             "Active competitor across Octocode and Lenovo LEAP innovation tracks.",
             "/static/images/scanner.jpg", "", "", ["CGIT", "Coding"], 6),
            ("participated", "NIT Youth Conclave", "National Tech Forum", "Participant", "2026",
             "Connected with builders, pitched student tech ideas, and sharpened product storytelling.",
             "/static/images/award.jpg", "", "", ["NIT", "Leadership"], 7),
            ("participated", "SSIPMT Navonmesh", "Campus Innovation Fest", "Participant", "2026",
             "Presented working student projects and mentored team collaboration.",
             "/static/images/desk.jpg", "", "", ["SSIPMT", "Campus"], 8),

            # 4. MY JOURNEY SO FAR
            ("journey", "Ashbourne Intelligence", "Full Stack Developer · US (Remote)", "Present", "Dec 2026 – Present",
             "Built & integrated scalable web features and APIs, improved testing & debugging workflows across sprints, and delivered end-to-end modules.",
             "/static/images/ashbourne-real.jpg", "", "", ["Experience", "Full Stack"], 1),
            ("journey", "UPMARK", "Founder · Raipur, India", "Founder", "Dec 2026 – Present",
             "Led product vision & brand strategy for a student venture, managing end-to-end execution from concept to launch.",
             "/static/images/upmark.jpg", "", "", ["Founder", "Startup", "Leadership"], 2),
            ("journey", "Cognizant", "Frontend Developer Intern · India (Remote)", "Internship", "Dec 2026 (1 mo)",
             "Created responsive UI components using HTML, CSS & JavaScript; improved cross-browser layout consistency and mobile usability.",
             "/static/images/cognifyz.jpg", "", "", ["Internship", "Frontend"], 3),
            ("journey", "CodeAlpha", "Frontend Developer Intern", "Internship", "Dec 2026 (1 mo)",
             "Built responsive web interfaces and improved user-friendly UI/UX flows.",
             "/static/images/codealpha-real.jpg", "", "", ["Internship", "Frontend"], 4),
            ("journey", "CREWAVE", "Campus Brand Ambassador · Raipur (Remote)", "Internship", "Dec 2026 (1 mo)",
             "Drove student outreach via campus promotional drives, increased event participation, and built campus community.",
             "/static/images/crewave-real.jpg", "", "", ["Community", "Leadership"], 5),
            ("journey", "OnPoint Media", "Digital Marketing & Content Intern (Remote)", "Internship", "Nov 2026 – Dec 2026",
             "Boosted online brand visibility through targeted content campaigns, structured content calendars, and campaign research.",
             "/static/images/onpointmedia.jpg", "", "", ["Marketing", "Content"], 6),
            ("journey", "SSIPMT, Raipur (CSVTU)", "B.Tech CSE (AI) · 75%", "Education", "Jul 2025 – Jul 2029",
             "Pursuing B.Tech in Computer Science & Engineering (AI) (75%) while leading 9+ hackathons and shipping 8+ live apps.",
             "/static/images/ssipmt-real.jpg", "", "", ["B.Tech", "75%", "AI"], 7),
            ("journey", "Holy Cross, Byron Bazar, Raipur", "Higher Secondary (PCM) · 75%", "Education", "2022 – 2024",
             "Completed Higher Secondary (PCM) with 75%, building strong foundations in Mathematics, Physics, debate, and sports.",
             "/static/images/holycross-real.jpg", "", "", ["PCM", "75%", "Raipur"], 8),
        ]
        cur.executemany(
            """INSERT INTO items (
                section, title, subtitle, badge, date_label, description,
                image_url, live_url, code_url, tags_json, sort_order, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [(s, t, sub, b, dl, d, img, lv, cd, json.dumps(tg), so, ts) for s, t, sub, b, dl, d, img, lv, cd, tg, so in seed_items],
        )

    # Ensure newly added School Achievements & Certificates sections are seeded on existing DBs too
    if cur.execute("SELECT COUNT(*) FROM items WHERE section = 'school'").fetchone()[0] == 0:
        ts = now_iso()
        school_seed = [
            ("school", "NCC 'C' Certificate (Grade 'A')", "National Cadet Corps", "Grade 'A'", "2024",
             "Earned NCC 'C' Certificate with Grade 'A', demonstrating discipline, teamwork, and leadership.",
             "/static/images/award.jpg", "", "", ["NCC", "Grade A", "Leadership"], 1),
            ("school", "Gold Medalist — Maths & English Olympiads", "Olympiad Winner", "Gold Medal", "2024",
             "Won Gold Medals in Mathematics and English Olympiads demonstrating strong analytical and problem-solving skills.",
             "/static/images/award.jpg", "", "", ["Gold Medal", "Olympiad", "School"], 2),
            ("school", "Robotics Certificates", "Robotics & Electronics", "Robotics", "School",
             "School-level robotics certificates and hands-on electronics participation.",
             "/static/images/scanner.jpg", "", "", ["Robotics", "Arduino", "School"], 3),
            ("school", "Debate & Sports Achievements", "Co-Curricular Excellence", "Achievement", "School",
             "Active participation and recognition in school debate competitions and sports events.",
             "/static/images/hackathon.jpg", "", "", ["Debate", "Sports", "School"], 4),
            ("school", "Higher Secondary (PCM) — 75%", "Holy Cross, Byron Bazar, Raipur", "Academics", "School",
             "Completed Higher Secondary (PCM stream) with 75% at Holy Cross, Byron Bazar, Raipur.",
             "/static/images/holycross-real.jpg", "", "", ["PCM", "75%", "Holy Cross"], 5),
        ]
        cur.executemany(
            """INSERT INTO items (
                section, title, subtitle, badge, date_label, description,
                image_url, live_url, code_url, tags_json, sort_order, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [(s, t, sub, b, dl, d, img, lv, cd, json.dumps(tg), so, ts) for s, t, sub, b, dl, d, img, lv, cd, tg, so in school_seed],
        )

    if cur.execute("SELECT COUNT(*) FROM items WHERE section = 'certificates'").fetchone()[0] == 0:
        ts = now_iso()
        cert_seed = [
            ("certificates", "AI Training Workshop", "Artificial Intelligence", "Certificate", "2026",
             "Completed structured Artificial Intelligence training workshop in 2026.",
             "/static/images/desk.jpg", "", "", ["AI", "Workshop"], 1),
            ("certificates", "Arduino, IoT & Raspberry Pi", "Hardware Workshops", "Certificate", "2026",
             "Completed hands-on workshops in Arduino Programming, IoT, and Raspberry Pi.",
             "/static/images/scanner.jpg", "", "", ["Arduino", "IoT", "Raspberry Pi"], 2),
            ("certificates", "Avishkar Certificate", "Participation Certificate", "Certificate", "2026",
             "Participated in Avishkar technical innovation event.",
             "/static/images/hackathon.jpg", "", "", ["Avishkar", "Innovation"], 3),
            ("certificates", "Tata — GenAI Data Analytics", "Tata Certification", "Verified", "2026",
             "Completed Tata GenAI Data Analytics certification in 2026.",
             "/static/images/desk.jpg", "", "", ["Tata", "GenAI", "Data Analytics"], 4),
            ("certificates", "NASA Space Apps Challenge", "Certificate", "Verified", "2026",
             "Completed NASA Space Apps Challenge exploring open Earth & space datasets.",
             "/static/images/earthnex.jpg", "", "", ["NASA", "Certificate"], 5),
            ("certificates", "SSIPMT Project Expo", "1st Position Certificate", "1st Place", "2026",
             "Awarded 1st Position at the SSIPMT Project Expo for hardware & software showcase.",
             "/static/images/award.jpg", "", "", ["Project Expo", "1st Place"], 6),
            ("certificates", "Lenovo LEAP Challenge 2026", "3rd Position Certificate", "3rd Place", "2026",
             "Awarded 3rd Position at the Lenovo LEAP Challenge 2026 innovation track.",
             "/static/images/award.jpg", "", "", ["Lenovo LEAP", "Winner"], 7),
            ("certificates", "NCC 'C' Certificate (Grade 'A')", "National Cadet Corps", "Grade 'A'", "2024",
             "Earned NCC 'C' Certificate with Grade 'A'.",
             "/static/images/award.jpg", "", "", ["NCC", "Grade A"], 8),
            ("certificates", "Gold Medalist: Maths & English Olympiads", "Olympiad Achievement", "Gold Medal", "2024",
             "Awarded Gold Medals in Mathematics and English Olympiads.",
             "/static/images/award.jpg", "", "", ["Gold Medal", "Olympiad"], 9),
            ("certificates", "Bharat Certificate", "National Recognition", "Certificate", "2026",
             "Awarded Bharat Certificate in 2026.",
             "/static/images/award.jpg", "", "", ["Bharat", "Certificate"], 10),
        ]
        cur.executemany(
            """INSERT INTO items (
                section, title, subtitle, badge, date_label, description,
                image_url, live_url, code_url, tags_json, sort_order, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [(s, t, sub, b, dl, d, img, lv, cd, json.dumps(tg), so, ts) for s, t, sub, b, dl, d, img, lv, cd, tg, so in cert_seed],
        )

    conn.commit()


def init_db() -> None:
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    init_db_on_conn(conn)
    conn.close()


init_db()


def require_admin(authorization: Optional[str] = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Admin login required")
    token = authorization[7:].strip()
    conn = get_db()
    row = conn.execute("SELECT token FROM sessions WHERE token = ?", (token,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=401, detail="Invalid or expired admin session")
    return token


def serialize_profile(row: sqlite3.Row, include_private: bool = False) -> Dict[str, Any]:
    return {
        "name": row["name"],
        "greeting": row["greeting"],
        "headline": row["headline"],
        "bio": row["bio"],
        "location": row["location"],
        "college": row["college"],
        "email": row["email"],
        "phone": row["phone"] if (include_private or row["show_phone"]) else "",
        "show_phone": bool(row["show_phone"]),
        "linkedin": row["linkedin"],
        "github": row["github"],
        "hackerrank": row["hackerrank"],
        "leetcode": row["leetcode"],
        "photo_url": row["photo_url"],
        "resume_url": row["resume_url"],
        "theme": row["theme"],
        "skills": json.loads(row["skills_json"] or "[]"),
        "certs": json.loads(row["certs_json"] or "[]"),
        "updated_at": row["updated_at"],
    }


def serialize_item(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "section": row["section"],
        "title": row["title"],
        "subtitle": row["subtitle"],
        "badge": row["badge"],
        "date_label": row["date_label"],
        "description": row["description"],
        "image_url": row["image_url"],
        "live_url": row["live_url"],
        "code_url": row["code_url"],
        "tags": json.loads(row["tags_json"] or "[]"),
        "sort_order": row["sort_order"],
    }


# ---- Models ----
class LoginIn(BaseModel):
    password: str


class PasswordChangeIn(BaseModel):
    old_password: str
    new_password: str


class ProfileIn(BaseModel):
    name: str
    greeting: str = ""
    headline: str = ""
    bio: str = ""
    location: str = ""
    college: str = ""
    email: str = ""
    phone: str = ""
    show_phone: bool = False
    linkedin: str = ""
    github: str = ""
    hackerrank: str = ""
    leetcode: str = ""
    photo_url: str = ""
    resume_url: str = ""
    theme: str = "peach"
    skills: List[str] = []
    certs: List[str] = []


class ItemIn(BaseModel):
    section: str
    title: str
    subtitle: str = ""
    badge: str = ""
    date_label: str = ""
    description: str = ""
    image_url: str = ""
    live_url: str = ""
    code_url: str = ""
    tags: List[str] = []
    sort_order: int = 0


# ---- Public Routes ----
@app.get("/api/health")
def health():
    return {"status": "ok", "service": "Smriti Singh Portfolio"}


@app.get("/api/portfolio")
def get_portfolio(authorization: Optional[str] = Header(default=None)):
    is_admin = False
    conn = get_db()
    if authorization and authorization.startswith("Bearer "):
        tok = authorization[7:].strip()
        is_admin = bool(conn.execute("SELECT 1 FROM sessions WHERE token = ?", (tok,)).fetchone())
    prof = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
    rows = conn.execute("SELECT * FROM items ORDER BY section, sort_order, id").fetchall()
    conn.close()

    grouped: Dict[str, List[Dict[str, Any]]] = {s: [] for s in ALLOWED_SECTIONS}
    for r in rows:
        if r["section"] in grouped:
            grouped[r["section"]].append(serialize_item(r))

    return {
        "profile": serialize_profile(prof, include_private=is_admin),
        "sections": grouped,
        "is_admin": is_admin,
    }


# ---- Admin Auth Routes ----
@app.post("/api/admin/login")
def admin_login(payload: LoginIn):
    conn = get_db()
    row = conn.execute("SELECT * FROM admin_auth WHERE id = 1").fetchone()
    if hash_pw(payload.password, row["salt"]) != row["password_hash"]:
        conn.close()
        raise HTTPException(status_code=401, detail="Wrong password")
    token = secrets.token_hex(24)
    conn.execute("INSERT INTO sessions (token, created_at) VALUES (?, ?)", (token, now_iso()))
    conn.commit()
    conn.close()
    return {"token": token}


@app.post("/api/admin/logout")
def admin_logout(token: str = Depends(require_admin)):
    conn = get_db()
    conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.post("/api/admin/password")
def admin_change_password(payload: PasswordChangeIn, token: str = Depends(require_admin)):
    if len(payload.new_password) < 4:
        raise HTTPException(status_code=400, detail="New password must be at least 4 characters")
    conn = get_db()
    row = conn.execute("SELECT * FROM admin_auth WHERE id = 1").fetchone()
    if hash_pw(payload.old_password, row["salt"]) != row["password_hash"]:
        conn.close()
        raise HTTPException(status_code=401, detail="Current password is incorrect")
    new_salt = secrets.token_hex(8)
    conn.execute(
        "UPDATE admin_auth SET password_hash = ?, salt = ?, updated_at = ? WHERE id = 1",
        (hash_pw(payload.new_password, new_salt), new_salt, now_iso()),
    )
    conn.commit()
    conn.close()
    return {"ok": True}


# ---- Admin CRUD Routes ----
@app.put("/api/admin/profile")
def update_profile(payload: ProfileIn, token: str = Depends(require_admin)):
    theme = payload.theme if payload.theme in ALLOWED_THEMES else DEFAULT_THEME
    conn = get_db()
    conn.execute(
        """UPDATE profile SET
            name=?, greeting=?, headline=?, bio=?, location=?, college=?, email=?, phone=?, show_phone=?,
            linkedin=?, github=?, hackerrank=?, leetcode=?, photo_url=?, resume_url=?, theme=?,
            skills_json=?, certs_json=?, updated_at=?
        WHERE id = 1""",
        (
            payload.name.strip(),
            payload.greeting.strip(),
            payload.headline.strip(),
            payload.bio.strip(),
            payload.location.strip(),
            payload.college.strip(),
            payload.email.strip(),
            payload.phone.strip(),
            1 if payload.show_phone else 0,
            payload.linkedin.strip(),
            payload.github.strip(),
            payload.hackerrank.strip(),
            payload.leetcode.strip(),
            payload.photo_url.strip(),
            payload.resume_url.strip(),
            theme,
            json.dumps([s.strip() for s in payload.skills if s.strip()]),
            json.dumps([c.strip() for c in payload.certs if c.strip()]),
            now_iso(),
        ),
    )
    row = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
    conn.commit()
    conn.close()
    return {"profile": serialize_profile(row, include_private=True)}


@app.post("/api/admin/items")
def create_item(payload: ItemIn, token: str = Depends(require_admin)):
    if payload.section not in ALLOWED_SECTIONS:
        raise HTTPException(status_code=400, detail="Invalid section")
    if not payload.title.strip():
        raise HTTPException(status_code=400, detail="Title is required")
    conn = get_db()
    cur = conn.cursor()
    order = payload.sort_order
    if order == 0:
        mx = cur.execute("SELECT COALESCE(MAX(sort_order), 0) FROM items WHERE section = ?", (payload.section,)).fetchone()[0]
        order = int(mx) + 1
    cur.execute(
        """INSERT INTO items (
            section, title, subtitle, badge, date_label, description,
            image_url, live_url, code_url, tags_json, sort_order, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            payload.section, payload.title.strip(), payload.subtitle.strip(), payload.badge.strip(),
            payload.date_label.strip(), payload.description.strip(), payload.image_url.strip(),
            payload.live_url.strip(), payload.code_url.strip(),
            json.dumps([t.strip() for t in payload.tags if t.strip()]), order, now_iso(),
        ),
    )
    new_id = cur.lastrowid
    row = cur.execute("SELECT * FROM items WHERE id = ?", (new_id,)).fetchone()
    conn.commit()
    conn.close()
    return {"item": serialize_item(row)}


@app.put("/api/admin/items/{item_id}")
def update_item(item_id: int, payload: ItemIn, token: str = Depends(require_admin)):
    if payload.section not in ALLOWED_SECTIONS:
        raise HTTPException(status_code=400, detail="Invalid section")
    conn = get_db()
    exists = conn.execute("SELECT id FROM items WHERE id = ?", (item_id,)).fetchone()
    if not exists:
        conn.close()
        raise HTTPException(status_code=404, detail="Item not found")
    conn.execute(
        """UPDATE items SET
            section=?, title=?, subtitle=?, badge=?, date_label=?, description=?,
            image_url=?, live_url=?, code_url=?, tags_json=?, sort_order=?, updated_at=?
        WHERE id = ?""",
        (
            payload.section, payload.title.strip(), payload.subtitle.strip(), payload.badge.strip(),
            payload.date_label.strip(), payload.description.strip(), payload.image_url.strip(),
            payload.live_url.strip(), payload.code_url.strip(),
            json.dumps([t.strip() for t in payload.tags if t.strip()]), payload.sort_order, now_iso(), item_id,
        ),
    )
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    conn.commit()
    conn.close()
    return {"item": serialize_item(row)}


@app.delete("/api/admin/items/{item_id}")
def delete_item(item_id: int, token: str = Depends(require_admin)):
    conn = get_db()
    conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.post("/api/admin/upload")
async def upload_photo(file: UploadFile = File(...), token: str = Depends(require_admin)):
    ext = Path(file.filename or "photo.jpg").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise HTTPException(status_code=400, detail="Upload a JPG, PNG, WEBP, or GIF image")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image too large (max 8 MB)")
    fname = f"upload_{uuid.uuid4().hex[:10]}{ext}"
    dest = UPLOAD_DIR / fname
    dest.write_bytes(data)
    return {"url": f"/static/uploads/{fname}", "filename": fname, "bytes": len(data)}


@app.get("/api/admin/export")
def export_backup(token: str = Depends(require_admin)):
    conn = get_db()
    prof = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
    rows = conn.execute("SELECT * FROM items ORDER BY section, sort_order, id").fetchall()
    conn.close()
    return JSONResponse(
        content={
            "exported_at": now_iso(),
            "profile": serialize_profile(prof, include_private=True),
            "items": [serialize_item(r) for r in rows],
        },
        headers={"Content-Disposition": 'attachment; filename="smriti_portfolio_backup.json"'},
    )


@app.middleware("http")
async def no_cache_html(request, call_next):
    resp = await call_next(request)
    if request.url.path == "/" or request.url.path.endswith((".html", ".js", ".css")):
        resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return resp


@app.get("/")
def serve_index():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/admin")
def serve_admin():
    return FileResponse(str(STATIC_DIR / "index.html"))


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8050"))
    print(f"\n  Smriti Singh Portfolio running at http://127.0.0.1:{port}\n")
    uvicorn.run(app, host="127.0.0.1", port=port)
