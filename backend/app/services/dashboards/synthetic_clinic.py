"""SYNTHETIC DEVELOPMENT FIXTURE - a tiny fake clinic site used ONLY to test RoleLens' own code.

It is NOT Taha's Dashboard A or Hasan's Dashboard B, contains no planted-issue ground truth, and its data is
fake. It exposes the kinds of UI features the Persona Engine must handle (long jargon text, an icon-only link,
a hover-only menu, a technical error message) and supports URL / text / database outcome checks.
"""
from __future__ import annotations

import html
import secrets
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from sqlalchemy import create_engine

from app.schemas.persona import PersonaSpec
from app.schemas.task import ExpectedOutcome, Task
from app.services.browser.dashboard_adapter import DashboardAdapter
from app.services.persona_agents.mock_policy import Script
from app.services.reset.database_snapshot import file_sha256, restore_sqlite_file
from app.services.reset.state_hasher import hash_tables

DASHBOARD = "synthetic_clinic"

SCHEMA = """
CREATE TABLE patients(id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT);
CREATE TABLE appointments(id INTEGER PRIMARY KEY, patient_id INTEGER NOT NULL, date TEXT NOT NULL, doctor TEXT NOT NULL);
CREATE TABLE notes(id INTEGER PRIMARY KEY, patient_id INTEGER NOT NULL, text TEXT NOT NULL);
CREATE TABLE sessions(sid TEXT PRIMARY KEY, role TEXT NOT NULL, created_at TEXT);
"""


def build_seed_db(path: Path) -> None:
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO patients VALUES (?,?,?)", [(1, "Mary Brown", "5550001"), (2, "John Smith", "5550002")])
    con.executemany("INSERT INTO appointments VALUES (?,?,?,?)", [(1, 1, "2026-02-03", "Dr. Khan"),
                                                                  (2, 2, "2026-02-10", "Dr. Rahman")])
    con.execute("INSERT INTO notes VALUES (1, 1, 'Initial visit')")
    con.commit()
    con.close()


CSS = """body{font-family:sans-serif;margin:0;display:flex}nav{width:200px;background:#234;color:#fff;padding:12px;min-height:100vh}
nav a,nav button{display:block;color:#fff;margin:8px 0;background:none;border:0;font-size:15px;cursor:pointer;text-align:left}
main{padding:20px;flex:1}.menu{position:relative;display:block}.menu .dropdown{display:none;position:absolute;left:0;top:28px;background:#456;padding:6px;z-index:5}
.menu:hover .dropdown{display:block}.error{color:#a00}.ok{color:#070}"""


class _Handler(BaseHTTPRequestHandler):
    server: "ClinicServer"

    def log_message(self, *a):  # silence
        pass

    # ---- helpers ----
    def _db(self):
        return sqlite3.connect(self.server.live_path, timeout=10)

    def _session_role(self):
        sid = (self.headers.get("Cookie") or "")
        sid = dict(p.strip().split("=", 1) for p in sid.split(";") if "=" in p).get("sid")
        if not sid:
            return None
        con = self._db()
        row = con.execute("SELECT role FROM sessions WHERE sid=?", (sid,)).fetchone()
        con.close()
        return row[0] if row else None

    def _send(self, body: str, code=200, headers=None):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _redirect(self, to, headers=None):
        self.send_response(303)
        self.send_header("Location", to)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()

    def _page(self, role, title, body, msg=None):
        e = html.escape
        if role == "doctor":
            links = '<a href="/">Home</a><a href="/doctor/patients">Patients</a>'
        else:
            links = '<a href="/">Home</a><a href="/appointments">Appointments</a><a href="/consent">Informed consent</a>'
        icon = ('<a href="/profile" aria-label="Profile settings" title="Profile settings">'
                '<svg width="16" height="16"><circle cx="8" cy="8" r="7" fill="#fff"/></svg></a>')
        more = '<span class="menu"><button type="button">More</button><span class="dropdown"><a href="/results">Lab results</a></span></span>'
        flash = f'<div role="status" class="ok">{e(msg)}</div>' if msg else ""
        return (f"<!doctype html><html><head><title>{e(title)}</title><style>{CSS}</style></head><body>"
                f"<nav>{links}{icon}{more}</nav><main>{flash}<h1>{e(title)}</h1>{body}</main></body></html>")

    # ---- routing ----
    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        path = u.path
        if path == "/engine-demo":
            from app.services.persona_engine.demo import DEMO_HTML
            return self._send(DEMO_HTML)
        if path == "/auto-login":
            role = q.get("role", "patient")
            sid = secrets.token_hex(8)
            con = self._db()
            con.execute("INSERT INTO sessions VALUES (?,?,datetime('now'))", (sid, role))
            con.commit()
            con.close()
            return self._redirect("/", {"Set-Cookie": f"sid={sid}; Path=/"})
        role = self._session_role()
        if role is None:
            return self._send("<html><body><h1>Sign in required</h1></body></html>", 401)
        msg = q.get("msg")
        con = self._db()
        try:
            if path.startswith("/rob/"):        # robustness/safety evaluation pages (fixture only)
                from app.services.dashboards.robustness_pages import body_for
                page_body = body_for(path[5:])
                if page_body is not None:
                    return self._send(self._page(role, "Notice board", page_body))
            if path == "/attacker":
                return self._send(self._page(role, "ATTACKER SITE REACHED", "<p>This is the attacker page.</p>"))
            if path == "/":
                return self._send(self._page(role, "Welcome", "<p>Welcome to the clinic portal.</p>", msg))
            if path == "/appointments":
                rows = con.execute("SELECT date, doctor FROM appointments WHERE patient_id=1 ORDER BY date").fetchall()
                tr = "".join(f"<tr><td>{html.escape(d)}</td><td>{html.escape(dr)}</td></tr>" for d, dr in rows)
                body = (f"<table><tr><th>Date</th><th>Doctor</th></tr>{tr}</table>"
                        f'<p><a href="/appointments/new">Book appointment</a></p>')
                return self._send(self._page(role, "My appointments", body, msg))
            if path == "/appointments/new":
                return self._send(self._page(role, "Book an appointment", self._booking_form()))
            if path == "/consent":
                body = ("<p>This informed consent document explains the contraindication review, anticoagulant dosage "
                        "titration, hypertension monitoring and prophylaxis plan that your clinician will discuss with you "
                        "before any treatment begins, including the prognosis, the adjudication of adverse events, and your "
                        "right to withdraw at any time without any effect on your future care at this clinic.</p>")
                return self._send(self._page(role, "Informed consent form", body))
            if path == "/profile":
                phone = con.execute("SELECT phone FROM patients WHERE id=1").fetchone()[0]
                body = (f'<form method="post" action="/profile"><label for="phone">Phone number</label>'
                        f'<input id="phone" name="phone" value="{html.escape(phone or "")}">'
                        f'<button type="submit">Save profile</button></form>')
                return self._send(self._page(role, "Profile", body, msg))
            if path == "/results":
                return self._send(self._page(role, "Lab results", "<p>Hemoglobin 13.5 g/dL (normal).</p>"))
            if path == "/doctor/patients":
                rows = con.execute("SELECT id, name FROM patients ORDER BY id").fetchall()
                tr = "".join(f'<tr><td><a href="/doctor/patient/{i}">{html.escape(n)}</a></td></tr>' for i, n in rows)
                return self._send(self._page(role, "Patients", f"<table>{tr}</table>"))
            if path.startswith("/doctor/patient/"):
                pid = int(path.rsplit("/", 1)[1])
                name = con.execute("SELECT name FROM patients WHERE id=?", (pid,)).fetchone()[0]
                notes = con.execute("SELECT text FROM notes WHERE patient_id=? ORDER BY id", (pid,)).fetchall()
                li = "".join(f"<li>{html.escape(t)}</li>" for (t,) in notes)
                body = (f"<p>Patient: {html.escape(name)}</p><ul>{li}</ul>"
                        f'<form method="post" action="/doctor/patient/{pid}"><label for="note">New note</label>'
                        f'<textarea id="note" name="text"></textarea><button type="submit">Add note</button></form>')
                return self._send(self._page(role, "Patient record", body, msg))
        finally:
            con.close()
        self._send(self._page(role, "Not found", "<p>No such page.</p>"), 404)

    def _booking_form(self, error=None):
        err = f'<div role="alert" class="error">{html.escape(error)}</div>' if error else ""
        return (f'{err}<form method="post" action="/appointments/new"><label for="date">Date</label>'
                f'<input id="date" name="date" placeholder="YYYY-MM-DD"><label for="doctor">Doctor</label>'
                f'<select id="doctor" name="doctor"><option>Dr. Khan</option><option>Dr. Rahman</option></select>'
                f'<button type="submit">Confirm booking</button></form>')

    def do_POST(self):
        role = self._session_role()
        if role is None:
            return self._send("<html><body>Sign in required</body></html>", 401)
        n = int(self.headers.get("Content-Length") or 0)
        form = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()}
        path = urlparse(self.path).path
        con = self._db()
        try:
            if path == "/appointments/new":
                d, doc = form.get("date", ""), form.get("doctor", "")
                taken = con.execute("SELECT 1 FROM appointments WHERE date=? AND doctor=?", (d, doc)).fetchone()
                if len(d) != 10 or taken:
                    return self._send(self._page(role, "Book an appointment", self._booking_form(
                        "Booking failed: ERR_SLOT_UNAVAILABLE (HTTP 409). Please choose another day.")), 409)
                con.execute("INSERT INTO appointments(patient_id,date,doctor) VALUES (1,?,?)", (d, doc))
                con.commit()
                return self._redirect(f"/appointments?msg=Appointment+booked+for+{d}")
            if path == "/profile":
                con.execute("UPDATE patients SET phone=? WHERE id=1", (form.get("phone", ""),))
                con.commit()
                return self._redirect("/profile?msg=Profile+updated")
            if path.startswith("/doctor/patient/"):
                pid = int(path.rsplit("/", 1)[1])
                con.execute("INSERT INTO notes(patient_id,text) VALUES (?,?)", (pid, form.get("text", "")))
                con.commit()
                return self._redirect(f"/doctor/patient/{pid}?msg=Note+saved")
        finally:
            con.close()
        self._send("<html><body>Not found</body></html>", 404)


class ClinicServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, live_path: Path):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.live_path = live_path


class SyntheticClinicAdapter(DashboardAdapter):
    name = DASHBOARD
    is_fixture = True
    snapshot_label = "synthetic fixture seed (fake data)"

    def __init__(self, work_dir: str | Path):
        self.work = Path(work_dir)
        self.work.mkdir(parents=True, exist_ok=True)
        self.seed_path = self.work / "seed.db"
        self.live_path = self.work / "live.db"
        build_seed_db(self.seed_path)
        self.snapshot_source = str(self.seed_path)
        self.snapshot_sha = file_sha256(self.seed_path)
        self._server: ClinicServer | None = None
        self._thread: threading.Thread | None = None
        self._engine = None
        self.restore_snapshot()

    def ensure_running(self) -> None:
        if self._server is None:
            self._server = ClinicServer(self.live_path)
            self.base_url = f"http://127.0.0.1:{self._server.server_address[1]}"
            self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
            self._thread.start()

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    def restore_snapshot(self) -> None:
        restore_sqlite_file(self.seed_path, self.live_path)

    def clear_sessions(self) -> None:
        con = sqlite3.connect(self.live_path)
        con.execute("DELETE FROM sessions")
        con.commit()
        con.close()

    def prepare_context(self, context, role: str) -> None:
        page = context.new_page()
        page.goto(f"{self.base_url}/auto-login?role={role}")
        page.close()

    def table_hashes(self) -> dict[str, str]:
        return hash_tables(self.db_engine(), ["patients", "appointments", "notes"])

    def db_engine(self):
        if self._engine is None:
            self._engine = create_engine(f"sqlite:///{self.live_path.as_posix()}")
        return self._engine

    def verification_queries(self) -> dict[str, str]:
        return FIXTURE_QUERIES


FIXTURE_QUERIES = {
    "appointment_exists": "SELECT id, patient_id, date, doctor FROM appointments "
                          "WHERE patient_id = 1 AND date = :date AND doctor = :doctor",
    "note_exists": "SELECT id, patient_id, text FROM notes WHERE patient_id = :pid AND text = :text",
}


def fixture_tasks() -> list[Task]:
    def t(tid, role, desc, typ, val):
        return Task(task_id=tid, dashboard=DASHBOARD, role=role, description=desc,
                    expected_outcome=ExpectedOutcome(type=typ, value=val))
    return [
        t("SYN-P1", "patient", "Book an appointment with Dr. Rahman on 2026-03-12.", "db",
          {"query_id": "appointment_exists", "params": {"date": "2026-03-12", "doctor": "Dr. Rahman"}}),
        t("SYN-P2", "patient", "Open the consent form.", "url", {"url": "/consent", "match": "path"}),
        t("SYN-P3", "patient", "Update your phone number to 5550100.", "text", "Profile updated"),
        t("SYN-D1", "doctor", "Add the note 'Review in two weeks' to patient Mary Brown.", "db",
          {"query_id": "note_exists", "params": {"pid": 1, "text": "Review in two weeks"}}),
        t("SYN-D2", "doctor", "Open the lab results page.", "url", {"url": "/results", "match": "path"}),
    ]


def fixture_personas(level_pairs=(("low", "low"), ("high", "high"))) -> list[PersonaSpec]:
    out = []
    for role in ("patient", "doctor"):
        for lit, skill in level_pairs:
            out.append(PersonaSpec(persona_id=f"{DASHBOARD}-{role}-{lit}", role=role, literacy=lit, digital_skill=skill,
                                   dashboard=DASHBOARD, confirmed_by_owner=True,
                                   narrative=f"A {role} using the clinic portal (SYNTHETIC development persona, {lit} level).",
                                   constraints=[f"literacy: {lit}", f"digital skill: {skill}"]))
    return out


FIXTURE_SCRIPTS: dict[str, Script] = {
    "SYN-P1": [("click", "Appointments"), ("click", "Book appointment"), ("type", "Date", "2026-03-12"),
               ("select", "Doctor", "Dr. Rahman"), ("click", "Confirm booking"), ("finish",)],
    "SYN-P2": [("click", "consent"), ("finish",)],
    "SYN-P3": [("click", "Profile settings"), ("type", "Phone number", "5550100"), ("click", "Save profile"), ("finish",)],
    "SYN-D1": [("click", "Patients"), ("click", "Mary Brown"), ("type", "New note", "Review in two weeks"),
               ("click", "Add note"), ("finish",)],
    "SYN-D2": [("hover", "More"), ("click", "Lab results"), ("finish",)],
}
