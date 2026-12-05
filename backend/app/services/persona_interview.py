"""Describe a person in plain words; get a persona spec the Persona Engine can enforce.

The owner answers short multiple-choice questions about one kind of user (no technical terms). Literacy and digital
skill levels are computed by fixed, documented rules (no model), so the same answers always give the same persona and
the mapping can be explained to the owner. The remaining answers become constraints and a narrative for the agent.
"""
from __future__ import annotations

import re

from app.schemas.persona import Level, PersonaSpec

# id -> (question, [(option_id, label, points)]).  {name} is replaced with the person's name.
QUESTIONS: list[dict] = [
    {"id": "age", "text": "How old is {name}?", "scores": None, "options": [
        ("under25", "Under 25", 0), ("25to44", "25 to 44", 0), ("45to64", "45 to 64", 0), ("65plus", "65 or older", 0)]},
    {"id": "reading", "text": "How does {name} read on a website?", "scores": "literacy", "options": [
        ("easy", "Reads long text easily", 2), ("short", "Prefers short sentences and simple words", 1),
        ("struggles", "Finds long text and hard words difficult", 0)]},
    {"id": "language", "text": "Is the site's language {name}'s first language?", "scores": "literacy", "options": [
        ("first", "Yes, it is their first language", 2), ("second_ok", "No, but they are comfortable with it", 1),
        ("second_limited", "No, and they know only a little of it", 0)]},
    {"id": "tech", "text": "How often does {name} use websites and apps?", "scores": "skill", "options": [
        ("daily", "Every day, for many different things", 2), ("sometimes", "Now and then, for familiar things", 1),
        ("rarely", "Rarely, and usually needs help", 0)]},
    {"id": "icons", "text": "Does {name} know what buttons with only a picture mean (menu, settings, search)?", "scores": "skill", "options": [
        ("yes", "Yes, usually", 2), ("some", "Some of them", 1), ("no", "No, they need words on buttons", 0)]},
    {"id": "patience", "text": "When {name} is stuck for a minute, they usually…", "scores": "skill", "options": [
        ("persist", "keep trying different things", 2), ("few", "try a few things, then ask for help", 1),
        ("quit", "give up quickly", 0)]},
    {"id": "device", "text": "What does {name} mostly use?", "scores": None, "options": [
        ("phone", "A phone", 0), ("tablet", "A tablet", 0), ("laptop", "A laptop or desktop computer", 0)]},
    {"id": "vision", "text": "Does {name} have trouble seeing small text?", "scores": None, "options": [
        ("no", "No", 0), ("larger", "Needs larger text", 0), ("low", "Has low vision", 0)]},
    {"id": "motor", "text": "Does {name} have trouble tapping or clicking small buttons?", "scores": None, "options": [
        ("no", "No", 0), ("sometimes", "Sometimes", 0), ("yes", "Yes, often", 0)]},
]
GOAL_MAX = 240
_LABELS = {q["id"]: {o[0]: o[1] for o in q["options"]} for q in QUESTIONS}
_POINTS = {q["id"]: {o[0]: o[2] for o in q["options"]} for q in QUESTIONS}


class InterviewError(ValueError):
    pass


def _level(points: int, low_max: int, med_max: int) -> Level:
    return "low" if points <= low_max else "medium" if points <= med_max else "high"


def literacy_from_points(points: int) -> Level:   # 0..4: low <= 1, medium 2-3, high 4
    return _level(points, 1, 3)


def skill_from_points(points: int) -> Level:      # 0..6: low <= 2, medium 3-4, high 5-6
    return _level(points, 2, 4)


def clean_text(text: str, limit: int = GOAL_MAX) -> str:
    """The goal is free text from the owner and ends up in the agent's prompt: strip control characters and cap the length."""
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", text or "")).strip()[:limit]


def build_persona(name: str, answers: dict[str, str], goal: str = "", *, dashboard: str | None = None,
                  persona_id: str | None = None) -> tuple[PersonaSpec, dict]:
    name = clean_text(name, 40)
    if not name:
        raise InterviewError("give this kind of user a name")
    missing = [q["id"] for q in QUESTIONS if q["id"] not in answers]
    if missing:
        raise InterviewError(f"unanswered questions: {', '.join(missing)}")
    for qid, ans in answers.items():
        if qid not in _LABELS or ans not in _LABELS[qid]:
            raise InterviewError(f"unknown answer {ans!r} for question {qid!r}")
    lit_pts = sum(_POINTS[q][answers[q]] for q in ("reading", "language"))
    skill_pts = sum(_POINTS[q][answers[q]] for q in ("tech", "icons", "patience"))
    literacy, skill = literacy_from_points(lit_pts), skill_from_points(skill_pts)

    constraints: list[str] = []
    if answers["device"] == "phone":
        constraints.append("uses a phone with a small screen")
    elif answers["device"] == "tablet":
        constraints.append("uses a tablet")
    if answers["vision"] == "larger":
        constraints.append("needs larger text")
    elif answers["vision"] == "low":
        constraints.append("has low vision")
    if answers["motor"] != "no":
        constraints.append("has trouble tapping small buttons" if answers["motor"] == "yes" else "sometimes mis-taps small buttons")
    if answers["language"] != "first":
        constraints.append("reads the site in a second language")

    age = _LABELS["age"][answers["age"]].lower()
    goal = clean_text(goal)
    when_stuck = {"persist": "keep trying different things", "few": "try a few things, then ask for help", "quit": "give up quickly"}[answers["patience"]]
    narrative = (f"{name} is {age if age.endswith('older') or age.startswith('under') else 'aged ' + age}. On websites, {name} "
                 f"{_LABELS['reading'][answers['reading']][0].lower() + _LABELS['reading'][answers['reading']][1:]}. "
                 f"{name} uses websites and apps: {_LABELS['tech'][answers['tech']][0].lower() + _LABELS['tech'][answers['tech']][1:]}. "
                 f"Buttons with only a picture: {_LABELS['icons'][answers['icons']][0].lower() + _LABELS['icons'][answers['icons']][1:]}. "
                 f"When stuck, {name} will {when_stuck}.")
    if goal:
        narrative += f" Goal on this site: {goal}"
    explanation = {
        "literacy": f"{literacy} ({lit_pts} of 4 points from reading comfort and language)",
        "digital_skill": f"{skill} ({skill_pts} of 6 points from how often they use apps, icon knowledge and patience)",
    }
    pid = persona_id or f"custom-{dashboard or 'any'}-{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')}"
    spec = PersonaSpec(persona_id=pid, role=name, literacy=literacy, digital_skill=skill, constraints=constraints,
                       narrative=narrative, confirmed_by_owner=False, dashboard=dashboard)
    return spec, explanation


def questions_for_ui() -> list[dict]:
    return [{"id": q["id"], "text": q["text"], "options": [{"id": o[0], "label": o[1]} for o in q["options"]]} for q in QUESTIONS]
