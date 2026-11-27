BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE evaluation_items (
    id SERIAL NOT NULL, 
    dataset VARCHAR(64) NOT NULL, 
    dataset_version VARCHAR(32) NOT NULL, 
    item_id VARCHAR(128) NOT NULL, 
    payload JSON NOT NULL, 
    ground_truth VARCHAR(64), 
    source VARCHAR(128), 
    is_synthetic BOOLEAN NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT uq_eval_item UNIQUE (dataset, dataset_version, item_id)
);

CREATE INDEX ix_evaluation_items_dataset ON evaluation_items (dataset);

CREATE TABLE experiments (
    experiment_id VARCHAR(64) NOT NULL, 
    name VARCHAR(200) NOT NULL, 
    seed INTEGER NOT NULL, 
    config JSON NOT NULL, 
    persona_config_version VARCHAR(64), 
    status VARCHAR(16) NOT NULL, 
    is_pilot BOOLEAN NOT NULL, 
    llm_provider VARCHAR(32), 
    llm_model VARCHAR(128), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (experiment_id)
);

CREATE TABLE labels (
    label_id SERIAL NOT NULL, 
    item_id VARCHAR(128) NOT NULL, 
    reviewer VARCHAR(64) NOT NULL, 
    verdict VARCHAR(64) NOT NULL, 
    note TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (label_id)
);

CREATE INDEX ix_labels_item_id ON labels (item_id);

CREATE TABLE llm_calls (
    call_id VARCHAR(64) NOT NULL, 
    run_id VARCHAR(64), 
    attempt INTEGER NOT NULL, 
    component VARCHAR(64) NOT NULL, 
    provider VARCHAR(32) NOT NULL, 
    model VARCHAR(128) NOT NULL, 
    model_version VARCHAR(128), 
    input_tokens INTEGER, 
    output_tokens INTEGER, 
    tokens_source VARCHAR(16) NOT NULL, 
    cost_usd FLOAT, 
    cost_basis VARCHAR(64), 
    latency_ms FLOAT, 
    status VARCHAR(16) NOT NULL, 
    error TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (call_id)
);

CREATE INDEX ix_llm_calls_run_id ON llm_calls (run_id);

CREATE TABLE persona_engine_configs (
    version VARCHAR(64) NOT NULL, 
    config JSON NOT NULL, 
    config_sha256 VARCHAR(64) NOT NULL, 
    git_commit VARCHAR(64), 
    frozen BOOLEAN NOT NULL, 
    frozen_at TIMESTAMP WITH TIME ZONE, 
    note TEXT, 
    PRIMARY KEY (version)
);

CREATE TABLE personas (
    persona_id VARCHAR(64) NOT NULL, 
    dashboard VARCHAR(64), 
    role VARCHAR(64) NOT NULL, 
    literacy VARCHAR(16) NOT NULL, 
    digital_skill VARCHAR(16) NOT NULL, 
    constraints JSON, 
    narrative TEXT NOT NULL, 
    confirmed_by_owner BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (persona_id)
);

CREATE TABLE snapshots (
    snapshot_id VARCHAR(64) NOT NULL, 
    dashboard VARCHAR(64) NOT NULL, 
    label VARCHAR(200) NOT NULL, 
    source_path TEXT, 
    sha256 VARCHAR(64), 
    is_synthetic_fixture BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (snapshot_id)
);

CREATE INDEX ix_snapshots_dashboard ON snapshots (dashboard);

CREATE TABLE tasks (
    task_id VARCHAR(64) NOT NULL, 
    dashboard VARCHAR(64) NOT NULL, 
    role VARCHAR(64) NOT NULL, 
    description TEXT NOT NULL, 
    expected_outcome_type VARCHAR(16) NOT NULL, 
    expected_outcome_value JSON, 
    max_steps INTEGER NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (task_id)
);

CREATE INDEX ix_tasks_dashboard ON tasks (dashboard);

CREATE TABLE runs (
    run_id VARCHAR(64) NOT NULL, 
    experiment_id VARCHAR(64), 
    run_key VARCHAR(128), 
    order_index INTEGER, 
    dashboard VARCHAR(64) NOT NULL, 
    role VARCHAR(64) NOT NULL, 
    task_id VARCHAR(64) NOT NULL, 
    condition VARCHAR(4) NOT NULL, 
    literacy_level VARCHAR(16), 
    digital_skill VARCHAR(16), 
    repetition INTEGER NOT NULL, 
    status VARCHAR(16) NOT NULL, 
    attempts INTEGER NOT NULL, 
    error TEXT, 
    success BOOLEAN, 
    outcome_type VARCHAR(16), 
    judge_based BOOLEAN, 
    outcome JSON, 
    termination_reason VARCHAR(64), 
    total_steps INTEGER NOT NULL, 
    backtracks INTEGER NOT NULL, 
    abandoned BOOLEAN NOT NULL, 
    total_cost FLOAT, 
    total_latency FLOAT, 
    total_tokens INTEGER NOT NULL, 
    initial_state_hash VARCHAR(64), 
    reset_metadata JSON, 
    persona_config_version VARCHAR(64), 
    persona_config JSON, 
    persona JSON, 
    llm_provider VARCHAR(32), 
    llm_model VARCHAR(128), 
    llm_model_version VARCHAR(128), 
    started_at TIMESTAMP WITH TIME ZONE, 
    completed_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (run_id), 
    FOREIGN KEY(experiment_id) REFERENCES experiments (experiment_id), 
    CONSTRAINT uq_run_key UNIQUE (experiment_id, run_key)
);

CREATE INDEX ix_runs_experiment_id ON runs (experiment_id);

CREATE INDEX ix_runs_status ON runs (status);

CREATE INDEX ix_runs_task_id ON runs (task_id);

CREATE TABLE findings (
    finding_id VARCHAR(64) NOT NULL, 
    run_id VARCHAR(64), 
    source VARCHAR(16) NOT NULL, 
    category VARCHAR(16) NOT NULL, 
    severity VARCHAR(16), 
    role VARCHAR(64), 
    task_id VARCHAR(64), 
    page TEXT, 
    element TEXT, 
    evidence JSON, 
    fingerprint VARCHAR(64), 
    trace_step_number INTEGER, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (finding_id), 
    FOREIGN KEY(run_id) REFERENCES runs (run_id) ON DELETE CASCADE
);

CREATE INDEX ix_findings_fingerprint ON findings (fingerprint);

CREATE INDEX ix_findings_run_id ON findings (run_id);

CREATE TABLE trace_steps (
    trace_id SERIAL NOT NULL, 
    run_id VARCHAR(64) NOT NULL, 
    condition VARCHAR(4), 
    step_number INTEGER NOT NULL, 
    action VARCHAR(32) NOT NULL, 
    target_id VARCHAR(32), 
    action_input JSON, 
    reasoning TEXT, 
    observation JSON, 
    screenshot_path TEXT, 
    screenshot_before_path TEXT, 
    reported_issue TEXT, 
    validation JSON, 
    execution JSON, 
    effects JSON, 
    engine_debug JSON, 
    page_url TEXT, 
    target_text TEXT, 
    target_descriptor TEXT, 
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (trace_id), 
    FOREIGN KEY(run_id) REFERENCES runs (run_id) ON DELETE CASCADE, 
    CONSTRAINT uq_trace_step UNIQUE (run_id, step_number)
);

CREATE INDEX ix_trace_steps_run_id ON trace_steps (run_id);

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

COMMIT;

