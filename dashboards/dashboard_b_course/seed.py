"""Rebuild CourseHub's SQLite database with fixed synthetic data.

Deterministic: running it twice gives byte-identical table contents, so the
snapshot reset (task A2) can call it before every run.
"""
import hashlib
import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.environ.get("COURSEHUB_DB", Path(__file__).with_name("coursehub.db")))

SCHEMA = """
CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
                    name TEXT NOT NULL, role TEXT NOT NULL CHECK (role IN ('student', 'teacher')));
CREATE TABLE courses (id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
                      teacher_id INTEGER NOT NULL REFERENCES users(id), seats INTEGER NOT NULL);
CREATE TABLE enrollments (student_id INTEGER REFERENCES users(id), course_id INTEGER REFERENCES courses(id),
                          PRIMARY KEY (student_id, course_id));
CREATE TABLE assignments (id INTEGER PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id),
                          title TEXT NOT NULL, description TEXT NOT NULL, due_date TEXT NOT NULL);
CREATE TABLE submissions (id INTEGER PRIMARY KEY, assignment_id INTEGER NOT NULL REFERENCES assignments(id),
                          student_id INTEGER NOT NULL REFERENCES users(id), answer TEXT NOT NULL,
                          submitted_at TEXT NOT NULL, grade INTEGER, feedback TEXT,
                          UNIQUE (assignment_id, student_id));
CREATE TABLE announcements (id INTEGER PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id),
                            title TEXT NOT NULL, body TEXT NOT NULL, posted_at TEXT NOT NULL);
"""
TABLES = ("announcements", "submissions", "assignments", "enrollments", "courses", "users")

# Test accounts: password for every account is "password123" (synthetic data only).
USERS = [
    (1, "t.khan", "Ayesha Khan", "teacher"),
    (2, "t.malik", "Bilal Malik", "teacher"),
    (3, "s.ahmed", "Sara Ahmed", "student"),
    (4, "s.raza", "Omar Raza", "student"),
    (5, "s.iqbal", "Hina Iqbal", "student"),
]
COURSES = [
    (1, "CS101", "Introduction to Programming", 1, 40),
    (2, "CS205", "Databases", 1, 30),
    (3, "MA110", "Calculus I", 2, 35),
    (4, "HS150", "Technical Writing", 2, 25),
]
ENROLLMENTS = [(3, 1), (3, 3), (4, 1), (4, 2), (5, 3)]
ASSIGNMENTS = [
    (1, 1, "Loops Practice", "Write a program that prints the first 20 even numbers.", "2026-12-05"),
    (2, 1, "Functions Quiz", "Answer the five questions about functions in plain text.", "2026-12-12"),
    (3, 2, "ER Diagram", "Describe an ER diagram for a library system.", "2026-12-08"),
    (4, 3, "Limits Worksheet", "Solve problems 1 to 10 from chapter 2.", "2026-12-06"),
]
SUBMISSIONS = [
    (1, 1, 4, "for i in range(1, 21): print(i * 2)", "2026-11-20 10:15", 88, "Good work, add comments."),
    (2, 4, 3, "Answers attached as text: 1) 0 2) 1 ...", "2026-11-21 09:00", 92, "Excellent."),
    (3, 1, 3, "i = 2\nwhile i <= 40: print(i); i += 2", "2026-11-22 14:30", None, None),
]
ANNOUNCEMENTS = [
    (1, 1, "Welcome to CS101", "Lectures are on Monday and Wednesday at 10:00 in Room 4.", "2026-11-01 08:00"),
    (2, 3, "Quiz moved", "The Calculus quiz is moved to Thursday 4 December.", "2026-11-18 12:00"),
    (3, 1, "Lab cancelled", "There is no lab session this Friday.", "2026-11-24 09:30"),
]


def seed(db_path: Path = DB_PATH) -> None:
    # Drop tables instead of deleting the file: on Windows the file cannot be deleted while the
    # running app or the backend's reset hasher still holds a connection to it.
    con = sqlite3.connect(db_path)
    with con:
        con.executescript("PRAGMA foreign_keys = OFF;" + "".join(
            f"DROP TABLE IF EXISTS {t};" for t in TABLES) + SCHEMA)
        # Fixed salt keeps hashes identical across resets so table hashes match (test accounts only).
        salt = "rolelens"
        digest = hashlib.pbkdf2_hmac("sha256", b"password123", salt.encode(), 1000).hex()
        pw = f"pbkdf2:sha256:1000${salt}${digest}"
        con.executemany("INSERT INTO users VALUES (?, ?, ?, ?, ?)", [(i, u, pw, n, r) for i, u, n, r in USERS])
        con.executemany("INSERT INTO courses VALUES (?, ?, ?, ?, ?)", COURSES)
        con.executemany("INSERT INTO enrollments VALUES (?, ?)", ENROLLMENTS)
        con.executemany("INSERT INTO assignments VALUES (?, ?, ?, ?, ?)", ASSIGNMENTS)
        con.executemany("INSERT INTO submissions VALUES (?, ?, ?, ?, ?, ?, ?)", SUBMISSIONS)
        con.executemany("INSERT INTO announcements VALUES (?, ?, ?, ?, ?)", ANNOUNCEMENTS)
    con.close()


if __name__ == "__main__":
    seed()
    print(f"Seeded {DB_PATH}")
