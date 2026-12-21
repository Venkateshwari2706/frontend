import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash

DB_PATH = Path(__file__).with_name("schemes.db")

def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def init_db():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS citizens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            citizen_code TEXT UNIQUE,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            age INTEGER NOT NULL,
            village TEXT,
            occupation TEXT,
            language TEXT DEFAULT 'Tamil',
            consent INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS schemes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            eligibility TEXT,
            documents TEXT,
            office TEXT,
            source TEXT
        );
        CREATE TABLE IF NOT EXISTS calls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            call_code TEXT UNIQUE,
            citizen_id INTEGER NOT NULL,
            status TEXT DEFAULT 'Pending',
            started_at TEXT,
            ended_at TEXT,
            duration_seconds INTEGER DEFAULT 0,
            language TEXT DEFAULT 'Tamil',
            notes TEXT DEFAULT '',
            FOREIGN KEY(citizen_id) REFERENCES citizens(id)
        );
        CREATE TABLE IF NOT EXISTS call_schemes (
            call_id INTEGER NOT NULL,
            scheme_id INTEGER NOT NULL,
            PRIMARY KEY(call_id, scheme_id),
            FOREIGN KEY(call_id) REFERENCES calls(id),
            FOREIGN KEY(scheme_id) REFERENCES schemes(id)
        );
        CREATE TABLE IF NOT EXISTS summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            call_id INTEGER UNIQUE NOT NULL,
            summary TEXT NOT NULL,
            interest TEXT,
            follow_up TEXT,
            FOREIGN KEY(call_id) REFERENCES calls(id)
        );
        CREATE TABLE IF NOT EXISTS sms_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sms_code TEXT UNIQUE,
            citizen_id INTEGER NOT NULL,
            call_id INTEGER,
            message TEXT NOT NULL,
            status TEXT DEFAULT 'Not sent (demo)',
            provider_ref TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(citizen_id) REFERENCES citizens(id),
            FOREIGN KEY(call_id) REFERENCES calls(id)
        );
        """)
        admin = con.execute("SELECT id FROM admins WHERE username=?", ("admin",)).fetchone()
        if not admin:
            con.execute("INSERT INTO admins(username,password_hash) VALUES (?,?)",
                        ("admin", generate_password_hash("ChangeMe123!")))
        count = con.execute("SELECT COUNT(*) FROM schemes").fetchone()[0]
        if count == 0:
            con.executemany("""INSERT INTO schemes
                (name,description,eligibility,documents,office,source)
                VALUES (?,?,?,?,?,?)""", [
                ("Illustrative Widow Pension Scheme", "Example record for prototype testing.",
                 "Example only: verify age, residence and other current official conditions.",
                 "Age proof; residence proof; relevant certificate; bank details only through official process.",
                 "Nearest authorised e-Sevai centre / relevant local welfare office (verify locally).",
                 "Replace with the current official government scheme URL."),
                ("Illustrative Student Support Scheme", "Example education assistance record.",
                 "Example only: verify course, income and institution conditions.",
                 "Student ID; bonafide certificate; income certificate if required.",
                 "College scholarship office / relevant department (verify locally).",
                 "Replace with the current official government scheme URL."),
                ("Illustrative Farmer Assistance Scheme", "Example agriculture support record.",
                 "Example only: verify landholding, crop and scheme-specific conditions.",
                 "Identity proof; land records if required; bank details through official process.",
                 "Agriculture extension office (verify locally).",
                 "Replace with the current official government scheme URL.")
            ])
