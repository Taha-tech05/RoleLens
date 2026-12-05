"""ORM models.

Required by the team guide: runs, trace_steps, tasks, personas, findings, labels.
Supporting tables: llm_calls, experiments, snapshots, evaluation_items,
persona_engine_configs (parameter freezes).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String,
                        Text, UniqueConstraint)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


class Base(DeclarativeBase):
    pass


class Task(Base):
    """Task format owned by Taha; we only store/read it."""
    __tablename__ = "tasks"
    task_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dashboard: Mapped[str] = mapped_column(String(64), index=True)
    role: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text)
    expected_outcome_type: Mapped[str] = mapped_column(String(16))  # url | text | db | judge
    expected_outcome_value: Mapped[dict | list | str | None] = mapped_column(JSON)
    max_steps: Mapped[int] = mapped_column(Integer, default=35)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Persona(Base):
    """Persona spec format owned by Taha."""
    __tablename__ = "personas"
    persona_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dashboard: Mapped[str | None] = mapped_column(String(64), nullable=True)
    role: Mapped[str] = mapped_column(String(64))
    literacy: Mapped[str] = mapped_column(String(16))
    digital_skill: Mapped[str] = mapped_column(String(16))
    constraints: Mapped[list | dict | None] = mapped_column(JSON, default=list)
    narrative: Mapped[str] = mapped_column(Text, default="")
    confirmed_by_owner: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Experiment(Base):
    __tablename__ = "experiments"
    experiment_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    seed: Mapped[int] = mapped_column(Integer)
    config: Mapped[dict] = mapped_column(JSON)  # full RunMatrixConfig for reconstruction
    persona_config_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="created")
    is_pilot: Mapped[bool] = mapped_column(Boolean, default=False)
    llm_provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    llm_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    runs: Mapped[list["Run"]] = relationship(back_populates="experiment")


class Snapshot(Base):
    """Registered approved seed snapshot for a dashboard."""
    __tablename__ = "snapshots"
    snapshot_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dashboard: Mapped[str] = mapped_column(String(64), index=True)
    label: Mapped[str] = mapped_column(String(200), default="")
    source_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_synthetic_fixture: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Run(Base):
    __tablename__ = "runs"
    __table_args__ = (UniqueConstraint("experiment_id", "run_key", name="uq_run_key"),
                      Index("ix_runs_status", "status"))
    run_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)
    experiment_id: Mapped[str | None] = mapped_column(ForeignKey("experiments.experiment_id"), nullable=True, index=True)
    run_key: Mapped[str | None] = mapped_column(String(128), nullable=True)  # dedup key
    order_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dashboard: Mapped[str] = mapped_column(String(64))
    role: Mapped[str] = mapped_column(String(64))
    task_id: Mapped[str] = mapped_column(String(64), index=True)
    condition: Mapped[str] = mapped_column(String(4))  # C1 | C2 | C3
    literacy_level: Mapped[str | None] = mapped_column(String(16), nullable=True)
    digital_skill: Mapped[str | None] = mapped_column(String(16), nullable=True)
    repetition: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|running|completed|failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    success: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    outcome_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    judge_based: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    outcome: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # full OutcomeResult
    termination_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    total_steps: Mapped[int] = mapped_column(Integer, default=0)
    backtracks: Mapped[int] = mapped_column(Integer, default=0)
    abandoned: Mapped[bool] = mapped_column(Boolean, default=False)
    total_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_latency: Mapped[float | None] = mapped_column(Float, nullable=True)  # seconds, wall clock
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    initial_state_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reset_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    persona_config_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    persona_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # frozen params used
    persona: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    llm_provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    llm_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    llm_model_version: Mapped[str | None] = mapped_column(String(128), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    experiment: Mapped[Experiment | None] = relationship(back_populates="runs")
    steps: Mapped[list["TraceStepRow"]] = relationship(back_populates="run", cascade="all, delete-orphan",
                                                       order_by="TraceStepRow.step_number")


class TraceStepRow(Base):
    __tablename__ = "trace_steps"
    __table_args__ = (UniqueConstraint("run_id", "step_number", name="uq_trace_step"),)
    trace_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.run_id", ondelete="CASCADE"), index=True)
    condition: Mapped[str | None] = mapped_column(String(4), nullable=True)
    step_number: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(32))
    target_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    action_input: Mapped[dict | str | None] = mapped_column(JSON, nullable=True)
    reasoning: Mapped[str | None] = mapped_column(Text, nullable=True)
    observation: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # what the AGENT saw
    screenshot_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    screenshot_before_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    reported_issue: Mapped[str | None] = mapped_column(Text, nullable=True)
    validation: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    execution: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # ok/error/effects
    effects: Mapped[list | None] = mapped_column(JSON, nullable=True)  # failed|backtrack|abandon|confusion|reported
    engine_debug: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # truncation log etc. (NOT agent visible)
    page_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_text: Mapped[str | None] = mapped_column(Text, nullable=True)  # as the AGENT saw it
    target_descriptor: Mapped[str | None] = mapped_column(Text, nullable=True)  # real DOM descriptor (researchers only)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    run: Mapped[Run] = relationship(back_populates="steps")


class Finding(Base):
    """Finding format owned by Taha. We write source='agent' rows only."""
    __tablename__ = "findings"
    finding_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)
    run_id: Mapped[str | None] = mapped_column(ForeignKey("runs.run_id", ondelete="CASCADE"), nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(16))  # agent | ux_agent | axe | detector
    category: Mapped[str] = mapped_column(String(16), default="usability")
    severity: Mapped[str | None] = mapped_column(String(16), nullable=True)
    role: Mapped[str | None] = mapped_column(String(64), nullable=True)
    task_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    page: Mapped[str | None] = mapped_column(Text, nullable=True)
    element: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence: Mapped[dict | list | str | None] = mapped_column(JSON, nullable=True)
    fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    trace_step_number: Mapped[int | None] = mapped_column(Integer, nullable=True)  # exact step attribution
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Label(Base):
    """Review labels (Hasan's format) and dataset annotations."""
    __tablename__ = "labels"
    label_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    item_id: Mapped[str] = mapped_column(String(128), index=True)  # finding_id or dataset item id
    reviewer: Mapped[str] = mapped_column(String(64))
    verdict: Mapped[str] = mapped_column(String(64))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LLMCall(Base):
    __tablename__ = "llm_calls"
    call_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)
    run_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)  # no FK: components may log without a run
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    component: Mapped[str] = mapped_column(String(64))
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(128))
    model_version: Mapped[str | None] = mapped_column(String(128), nullable=True)
    prompt_hash: Mapped[str | None] = mapped_column(String(16), nullable=True)      # sha256[:16] of the system prompt actually sent
    prompt_version: Mapped[str | None] = mapped_column(String(64), nullable=True)   # human label, bumped when the prompt text changes
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_source: Mapped[str] = mapped_column(String(16), default="provider")  # provider | estimated
    cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_basis: Mapped[str | None] = mapped_column(String(64), nullable=True)  # pricing source / unknown
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="ok")  # ok | error
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PersonaEngineConfigRow(Base):
    """Frozen Persona Engine parameter versions."""
    __tablename__ = "persona_engine_configs"
    version: Mapped[str] = mapped_column(String(64), primary_key=True)
    config: Mapped[dict] = mapped_column(JSON)
    config_sha256: Mapped[str] = mapped_column(String(64))
    git_commit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    frozen: Mapped[bool] = mapped_column(Boolean, default=False)
    frozen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class EvaluationItem(Base):
    __tablename__ = "evaluation_items"
    __table_args__ = (UniqueConstraint("dataset", "dataset_version", "item_id", name="uq_eval_item"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset: Mapped[str] = mapped_column(String(64), index=True)  # judge | ux_critique | ...
    dataset_version: Mapped[str] = mapped_column(String(32))
    item_id: Mapped[str] = mapped_column(String(128))
    payload: Mapped[dict] = mapped_column(JSON)
    ground_truth: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
