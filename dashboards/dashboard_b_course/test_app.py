"""Clean-version check: both roles can complete all 5 tasks, and reseeding is deterministic.

Run: python -m unittest test_app   (from dashboards/dashboard_b_course)
"""
import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

os.environ["COURSEHUB_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")

import app as coursehub  # noqa: E402
from seed import DB_PATH, seed  # noqa: E402


def table_hash() -> str:
    con = sqlite3.connect(DB_PATH)
    rows = [con.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall()
            for t in ("users", "courses", "enrollments", "assignments", "submissions", "announcements")]
    con.close()
    return hashlib.sha256(repr(rows).encode()).hexdigest()


def q(sql, *args):
    con = sqlite3.connect(DB_PATH)
    row = con.execute(sql, args).fetchone()
    con.close()
    return row


class CourseHubTasks(unittest.TestCase):
    def setUp(self):
        seed()
        self.c = coursehub.app.test_client()

    def login(self, username):
        r = self.c.post("/login", data={"username": username, "password": "password123"}, follow_redirects=True)
        self.assertEqual(r.status_code, 200)
        return r

    def test_reseed_is_deterministic(self):
        first = table_hash()
        seed()
        self.assertEqual(first, table_hash())

    def test_bad_login_and_role_guard(self):
        r = self.c.post("/login", data={"username": "s.ahmed", "password": "nope"})
        self.assertIn(b"Wrong username or password", r.data)
        self.login("s.ahmed")
        self.assertEqual(self.c.get("/teacher").status_code, 403)

    def test_student_tasks(self):
        self.assertIn(b"Welcome, Sara Ahmed", self.login("s.ahmed").data)
        # 1. submit assignment through the 3-step wizard (Functions Quiz, id 2)
        self.c.get("/student/assignments/2/submit?step=1")
        self.c.post("/student/assignments/2/submit?step=2", data={"answer": "My answers"})
        self.assertIn(b"My answers", self.c.get("/student/assignments/2/submit?step=3").data)
        r = self.c.post("/student/assignments/2/submit?step=3", follow_redirects=True)
        self.assertIn("was submitted".encode(), r.data)
        self.assertIsNotNone(q("SELECT 1 FROM submissions WHERE assignment_id=2 AND student_id=3"))
        # 2. check grade
        self.assertIn(b"92", self.c.get("/student/grades").data)
        # 3. register for a course
        r = self.c.post("/student/courses/4/register", follow_redirects=True)
        self.assertIn(b"registered for HS150", r.data)
        self.assertIsNotNone(q("SELECT 1 FROM enrollments WHERE student_id=3 AND course_id=4"))
        # 4. read announcements
        self.assertIn(b"Quiz moved", self.c.get("/student/announcements").data)
        # 5. resubmit is possible and empty answers are refused
        r = self.c.post("/student/assignments/2/submit?step=2", data={"answer": "  "}, follow_redirects=True)
        self.assertIn(b"Please write your answer", r.data)

    def test_full_course_refuses_registration(self):
        con = sqlite3.connect(DB_PATH)
        con.execute("UPDATE courses SET seats = (SELECT COUNT(*) FROM enrollments WHERE course_id = 4) WHERE id = 4")
        con.commit()
        con.close()
        self.login("s.ahmed")
        r = self.c.post("/student/courses/4/register", follow_redirects=True)
        self.assertIn(b"is full", r.data)
        self.assertIsNone(q("SELECT 1 FROM enrollments WHERE student_id=3 AND course_id=4"))

    def test_student_cannot_open_unenrolled_assignment(self):
        self.login("s.iqbal")  # enrolled only in MA110
        self.assertEqual(self.c.get("/student/assignments/1/submit").status_code, 404)

    def test_teacher_tasks(self):
        self.assertIn(b"Welcome, Ayesha Khan", self.login("t.khan").data)
        # 1. create assignment
        self.c.post("/teacher/assignments", data={"course_id": 1, "title": "Arrays", "description": "x",
                                                  "due_date": "2026-12-20"})
        self.assertIsNotNone(q("SELECT 1 FROM assignments WHERE title='Arrays'"))
        # 2. grade submission (id 3 is ungraded)
        r = self.c.post("/teacher/submissions/3", data={"grade": 75, "feedback": "OK"}, follow_redirects=True)
        self.assertIn(b"Saved grade 75", r.data)
        self.assertEqual(q("SELECT grade FROM submissions WHERE id=3")[0], 75)
        # 3. post announcement
        self.c.post("/teacher/announcements", data={"course_id": 2, "title": "Exam room", "body": "Hall B"})
        self.assertIsNotNone(q("SELECT 1 FROM announcements WHERE title='Exam room'"))
        # 4. view roster
        self.assertIn(b"Omar Raza", self.c.get("/teacher/roster").data)
        # 5. change a due date
        self.c.post("/teacher/assignments/1/due", data={"due_date": "2026-12-15"})
        self.assertEqual(q("SELECT due_date FROM assignments WHERE id=1")[0], "2026-12-15")

    def test_teacher_cannot_touch_other_teachers_course(self):
        self.login("t.khan")
        self.assertEqual(self.c.post("/teacher/announcements",
                                     data={"course_id": 3, "title": "x", "body": "y"}).status_code, 404)
        self.assertEqual(self.c.post("/teacher/submissions/2", data={"grade": 1}).status_code, 404)


class PlantedVersion(unittest.TestCase):
    """With every flag on, all pages still render and the site differs from the clean version."""
    PAGES = {"s.ahmed": ["/student", "/student/courses", "/student/assignments", "/student/assignments/2/submit?step=1",
                         "/student/grades", "/student/announcements"],
             "t.khan": ["/teacher", "/teacher/assignments", "/teacher/submissions", "/teacher/submissions/3",
                        "/teacher/announcements", "/teacher/roster"]}

    def setUp(self):
        seed()
        path = Path(tempfile.mkdtemp()) / "flags.json"
        path.write_text(json.dumps({f"p{n:02d}": True for n in range(1, 28)}))
        coursehub.FLAGS_FILE = str(path)
        self.addCleanup(setattr, coursehub, "FLAGS_FILE", None)

    def test_pages_render_with_all_flags(self):
        for user, pages in self.PAGES.items():
            c = coursehub.app.test_client()
            c.post("/login", data={"username": user, "password": "password123"})
            for page in pages:
                planted = c.get(page)
                self.assertEqual(planted.status_code, 200, page)
                coursehub.FLAGS_FILE = None
                self.assertNotEqual(planted.data, c.get(page).data, f"{page} has no planted issue")
                self.setUp()
                c.post("/login", data={"username": user, "password": "password123"})


if __name__ == "__main__":
    unittest.main()
