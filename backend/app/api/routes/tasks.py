"""Task endpoints. Task format owner is Taha (T3); these let Ali's runner/checker read tasks now
and are a stand-in until Taha's real task-setup API exists."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Task as TaskRow
from app.schemas.task import ExpectedOutcome, Task
from app.services.tasks.validation import validate_task

router = APIRouter(prefix="/tasks", tags=["tasks"])


def row_to_task(r: TaskRow) -> Task:
    return Task(task_id=r.task_id, dashboard=r.dashboard, role=r.role, description=r.description,
                expected_outcome=ExpectedOutcome(type=r.expected_outcome_type, value=r.expected_outcome_value),
                max_steps=r.max_steps)


def upsert_task(db: Session, t: Task) -> None:
    row = db.get(TaskRow, t.task_id) or TaskRow(task_id=t.task_id)
    row.dashboard, row.role, row.description = t.dashboard, t.role, t.description
    row.expected_outcome_type, row.expected_outcome_value = t.expected_outcome.type, t.expected_outcome.value
    row.max_steps = t.max_steps
    db.add(row)


@router.post("", response_model=Task)
def create_task(t: Task, db: Session = Depends(get_db)):
    try:
        t = validate_task(t)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    upsert_task(db, t)
    return t


@router.get("", response_model=list[Task])
def list_tasks(dashboard: str | None = None, role: str | None = None, db: Session = Depends(get_db)):
    q = db.query(TaskRow)
    if dashboard:
        q = q.filter(TaskRow.dashboard == dashboard)
    if role:
        q = q.filter(TaskRow.role == role)
    return [row_to_task(r) for r in q.order_by(TaskRow.task_id).all()]


@router.get("/{task_id}", response_model=Task)
def get_task(task_id: str, db: Session = Depends(get_db)):
    r = db.get(TaskRow, task_id)
    if not r:
        raise HTTPException(404, "task not found")
    return row_to_task(r)
