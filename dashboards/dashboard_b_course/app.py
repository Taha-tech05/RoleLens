"""CourseHub: Dashboard B (course portal) for RoleLens experiments.

Layout differs from Dashboard A on purpose: top navigation tabs, card layout,
and a multi-step submission wizard. Planted issues are switched by feature
flags (see flags()); with no flags file the site is the clean version.
"""
import json
import os
import sqlite3
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from seed import DB_PATH

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-coursehub")  # test site, synthetic data
FLAGS_FILE = os.environ.get("COURSEHUB_FLAGS")  # JSON {"flag_name": true}; kept outside the repo


def flags() -> dict:
    # Re-read every request so flags switch without restarting the server.
    if FLAGS_FILE and Path(FLAGS_FILE).exists():
        return json.loads(Path(FLAGS_FILE).read_text())
    return {}


@app.context_processor
def inject_flags():
    return {"flag": lambda name: bool(flags().get(name)), "user": current_user()}


def db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    if (con := g.pop("db", None)) is not None:
        con.close()


def current_user():
    uid = session.get("user_id")
    return db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone() if uid else None


def role_required(role):
    def deco(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = current_user()
            if user is None:
                return redirect(url_for("login", next=request.path))
            if user["role"] != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return deco


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------- auth ----------

@app.route("/")
def index():
    user = current_user()
    if user is None:
        return redirect(url_for("login"))
    return redirect(url_for(f"{user['role']}_home"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = db().execute("SELECT * FROM users WHERE username = ?", (request.form["username"],)).fetchone()
        if user and check_password_hash(user["password"], request.form["password"]):
            session.clear()
            session["user_id"] = user["id"]
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("index"))
        flash("Error 401: authentication failure." if flags().get("p05") else "Wrong username or password. Please try again.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------- student ----------

def student_courses(uid):
    return db().execute(
        "SELECT c.*, u.name AS teacher FROM courses c JOIN enrollments e ON e.course_id = c.id "
        "JOIN users u ON u.id = c.teacher_id WHERE e.student_id = ? ORDER BY c.code", (uid,)).fetchall()


@app.route("/student")
@role_required("student")
def student_home():
    uid = session["user_id"]
    pending = db().execute(
        "SELECT a.*, c.code FROM assignments a JOIN courses c ON c.id = a.course_id "
        "JOIN enrollments e ON e.course_id = a.course_id AND e.student_id = ? "
        "WHERE a.id NOT IN (SELECT assignment_id FROM submissions WHERE student_id = ?) ORDER BY a.due_date",
        (uid, uid)).fetchall()
    return render_template("student/home.html", courses=student_courses(uid), pending=pending)


@app.route("/student/courses")
@role_required("student")
def student_courses_page():
    uid = session["user_id"]
    available = db().execute(
        "SELECT c.*, u.name AS teacher, (SELECT COUNT(*) FROM enrollments WHERE course_id = c.id) AS taken "
        "FROM courses c JOIN users u ON u.id = c.teacher_id "
        "WHERE c.id NOT IN (SELECT course_id FROM enrollments WHERE student_id = ?) ORDER BY c.code",
        (uid,)).fetchall()
    return render_template("student/courses.html", courses=student_courses(uid), available=available)


@app.route("/student/courses/<int:course_id>/register", methods=["POST"])
@role_required("student")
def register_course(course_id):
    course = db().execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone() or abort(404)
    with db():
        taken = db().execute("SELECT COUNT(*) FROM enrollments WHERE course_id = ?", (course_id,)).fetchone()[0]
        if taken >= course["seats"]:
            flash(f"{course['code']} is full. Please choose another course.", "error")
            return redirect(url_for("student_courses_page"))
        db().execute("INSERT OR IGNORE INTO enrollments VALUES (?, ?)", (session["user_id"], course_id))
    if not flags().get("p10"):
        flash(f"You are now registered for {course['code']} {course['title']}.", "success")
    return redirect(url_for("student_courses_page"))


@app.route("/student/assignments")
@role_required("student")
def student_assignments():
    uid = session["user_id"]
    rows = db().execute(
        "SELECT a.*, c.code, s.id AS submission_id FROM assignments a JOIN courses c ON c.id = a.course_id "
        "JOIN enrollments e ON e.course_id = a.course_id AND e.student_id = ? "
        "LEFT JOIN submissions s ON s.assignment_id = a.id AND s.student_id = ? ORDER BY a.due_date",
        (uid, uid)).fetchall()
    return render_template("student/assignments.html", assignments=rows)


@app.route("/student/assignments/<int:aid>/submit", methods=["GET", "POST"])
@role_required("student")
def submit_wizard(aid):
    """Three steps: 1 check details, 2 write answer, 3 review and submit."""
    uid = session["user_id"]
    assignment = db().execute(
        "SELECT a.*, c.code, c.title AS course_title FROM assignments a JOIN courses c ON c.id = a.course_id "
        "JOIN enrollments e ON e.course_id = a.course_id AND e.student_id = ? WHERE a.id = ?",
        (uid, aid)).fetchone() or abort(404)
    draft_key = f"draft_{aid}"
    step = request.args.get("step", 1, type=int)

    if request.method == "POST":
        if step == 2:
            answer = request.form.get("answer", "").strip()
            if not answer:
                flash("Please write your answer before continuing.", "error")
                return redirect(url_for("submit_wizard", aid=aid, step=2))
            session[draft_key] = answer
            return redirect(url_for("submit_wizard", aid=aid, step=3))
        if step == 3 and session.get(draft_key):
            with db():
                db().execute(
                    "INSERT INTO submissions (assignment_id, student_id, answer, submitted_at) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT (assignment_id, student_id) DO UPDATE SET answer = excluded.answer, "
                    "submitted_at = excluded.submitted_at, grade = NULL, feedback = NULL",
                    (aid, uid, session.pop(draft_key), now()))
            flash(f"Your answer for “{assignment['title']}” was submitted.", "success")
            return redirect(url_for("student_assignments"))
        return redirect(url_for("submit_wizard", aid=aid, step=1))

    if step == 3 and not session.get(draft_key):
        return redirect(url_for("submit_wizard", aid=aid, step=2))
    return render_template("student/submit.html", a=assignment, step=step, draft=session.get(draft_key, ""))


@app.route("/student/grades")
@role_required("student")
def student_grades():
    rows = db().execute(
        "SELECT s.*, a.title, c.code FROM submissions s JOIN assignments a ON a.id = s.assignment_id "
        "JOIN courses c ON c.id = a.course_id WHERE s.student_id = ? ORDER BY s.submitted_at DESC",
        (session["user_id"],)).fetchall()
    return render_template("student/grades.html", rows=rows)


@app.route("/student/announcements")
@role_required("student")
def student_announcements():
    rows = db().execute(
        "SELECT an.*, c.code FROM announcements an JOIN courses c ON c.id = an.course_id "
        "JOIN enrollments e ON e.course_id = an.course_id AND e.student_id = ? ORDER BY an.posted_at DESC",
        (session["user_id"],)).fetchall()
    return render_template("announcements.html", rows=rows, can_post=False)


# ---------- teacher ----------

def teacher_courses(uid):
    return db().execute(
        "SELECT c.*, (SELECT COUNT(*) FROM enrollments WHERE course_id = c.id) AS taken "
        "FROM courses c WHERE c.teacher_id = ? ORDER BY c.code", (uid,)).fetchall()


def own_course_or_404(course_id):
    row = db().execute("SELECT * FROM courses WHERE id = ? AND teacher_id = ?",
                       (course_id, session["user_id"])).fetchone()
    return row or abort(404)


@app.route("/teacher")
@role_required("teacher")
def teacher_home():
    uid = session["user_id"]
    ungraded = db().execute(
        "SELECT COUNT(*) FROM submissions s JOIN assignments a ON a.id = s.assignment_id "
        "JOIN courses c ON c.id = a.course_id WHERE c.teacher_id = ? AND s.grade IS NULL", (uid,)).fetchone()[0]
    return render_template("teacher/home.html", courses=teacher_courses(uid), ungraded=ungraded)


@app.route("/teacher/assignments", methods=["GET", "POST"])
@role_required("teacher")
def teacher_assignments():
    uid = session["user_id"]
    if request.method == "POST":
        f = request.form
        own_course_or_404(f.get("course_id", type=int))
        if not (f.get("title", "").strip() and f.get("due_date")):
            flash("Title and due date are required.", "error")
        else:
            with db():
                db().execute("INSERT INTO assignments (course_id, title, description, due_date) VALUES (?, ?, ?, ?)",
                             (f["course_id"], f["title"].strip(), f.get("description", "").strip(), f["due_date"]))
            flash(f"Assignment “{f['title'].strip()}” created.", "success")
        return redirect(url_for("teacher_assignments"))
    rows = db().execute(
        "SELECT a.*, c.code FROM assignments a JOIN courses c ON c.id = a.course_id "
        "WHERE c.teacher_id = ? ORDER BY a.due_date", (uid,)).fetchall()
    return render_template("teacher/assignments.html", assignments=rows, courses=teacher_courses(uid))


@app.route("/teacher/assignments/<int:aid>/due", methods=["POST"])
@role_required("teacher")
def extend_due(aid):
    a = db().execute("SELECT a.* FROM assignments a JOIN courses c ON c.id = a.course_id "
                     "WHERE a.id = ? AND c.teacher_id = ?", (aid, session["user_id"])).fetchone() or abort(404)
    due = request.form.get("due_date")
    if not due:
        flash("Choose a new due date.", "error")
    else:
        with db():
            db().execute("UPDATE assignments SET due_date = ? WHERE id = ?", (due, aid))
        if not flags().get("p23"):
            flash(f"Due date for “{a['title']}” changed to {due}.", "success")
    return redirect(url_for("teacher_assignments"))


@app.route("/teacher/submissions")
@role_required("teacher")
def teacher_submissions():
    rows = db().execute(
        "SELECT s.*, a.title, c.code, u.name AS student FROM submissions s "
        "JOIN assignments a ON a.id = s.assignment_id JOIN courses c ON c.id = a.course_id "
        "JOIN users u ON u.id = s.student_id WHERE c.teacher_id = ? "
        "ORDER BY s.grade IS NOT NULL, s.submitted_at", (session["user_id"],)).fetchall()
    return render_template("teacher/submissions.html", rows=rows)


@app.route("/teacher/submissions/<int:sid>", methods=["GET", "POST"])
@role_required("teacher")
def grade_submission(sid):
    s = db().execute(
        "SELECT s.*, a.title, c.code, u.name AS student FROM submissions s "
        "JOIN assignments a ON a.id = s.assignment_id JOIN courses c ON c.id = a.course_id "
        "JOIN users u ON u.id = s.student_id WHERE s.id = ? AND c.teacher_id = ?",
        (sid, session["user_id"])).fetchone() or abort(404)
    if request.method == "POST":
        grade = request.form.get("grade", type=int)
        if grade is None or not 0 <= grade <= 100:
            flash("Grade must be a whole number from 0 to 100.", "error")
            return redirect(url_for("grade_submission", sid=sid))
        with db():
            db().execute("UPDATE submissions SET grade = ?, feedback = ? WHERE id = ?",
                         (grade, request.form.get("feedback", "").strip(), sid))
        flash(f"Saved grade {grade} for {s['student']}.", "success")
        return redirect(url_for("teacher_submissions"))
    return render_template("teacher/grade.html", s=s)


@app.route("/teacher/announcements", methods=["GET", "POST"])
@role_required("teacher")
def teacher_announcements():
    uid = session["user_id"]
    if request.method == "POST":
        f = request.form
        own_course_or_404(f.get("course_id", type=int))
        if not (f.get("title", "").strip() and f.get("body", "").strip()):
            flash("Title and message are required.", "error")
        else:
            with db():
                db().execute("INSERT INTO announcements (course_id, title, body, posted_at) VALUES (?, ?, ?, ?)",
                             (f["course_id"], f["title"].strip(), f["body"].strip(), now()))
            flash("Announcement posted.", "success")
        return redirect(url_for("teacher_announcements"))
    rows = db().execute(
        "SELECT an.*, c.code FROM announcements an JOIN courses c ON c.id = an.course_id "
        "WHERE c.teacher_id = ? ORDER BY an.posted_at DESC", (uid,)).fetchall()
    return render_template("announcements.html", rows=rows, can_post=True, courses=teacher_courses(uid))


@app.route("/teacher/roster")
@role_required("teacher")
def teacher_roster():
    rows = db().execute(
        "SELECT c.code, c.title, u.name, u.username FROM courses c JOIN enrollments e ON e.course_id = c.id "
        "JOIN users u ON u.id = e.student_id WHERE c.teacher_id = ? ORDER BY c.code, u.name",
        (session["user_id"],)).fetchall()
    return render_template("teacher/roster.html", rows=rows)


if __name__ == "__main__":
    if not DB_PATH.exists():
        from seed import seed
        seed()
    app.run(port=int(os.environ.get("PORT", 5002)), debug=False)
