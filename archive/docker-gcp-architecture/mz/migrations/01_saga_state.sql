-- Saga State Table for Workflow Orchestration
--
-- This table stores the state of long-running saga workflows,
-- enabling crash recovery and monitoring of multi-step business processes.

CREATE TABLE IF NOT EXISTS saga_state (
    saga_id TEXT PRIMARY KEY,
    saga_type TEXT NOT NULL,
    state TEXT NOT NULL,
    context JSONB DEFAULT '{}'::jsonb,
    completed_steps TEXT[] DEFAULT ARRAY[]::TEXT[],
    current_step TEXT,
    error TEXT,
    started_at TIMESTAMP WITH TIME ZONE NOT NULL,
    completed_at TIMESTAMP WITH TIME ZONE,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,

    -- Constraints
    CONSTRAINT valid_state CHECK (
        state IN (
            'started',
            'running',
            'completed',
            'failed',
            'compensating',
            'compensated',
            'timed_out'
        )
    )
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_saga_state_state ON saga_state(state);
CREATE INDEX IF NOT EXISTS idx_saga_state_type ON saga_state(saga_type);
CREATE INDEX IF NOT EXISTS idx_saga_state_started_at ON saga_state(started_at);
CREATE INDEX IF NOT EXISTS idx_saga_state_updated_at ON saga_state(updated_at);

-- Index for finding timed out sagas
CREATE INDEX IF NOT EXISTS idx_saga_running_started
    ON saga_state(started_at)
    WHERE state = 'running';

-- Comments
COMMENT ON TABLE saga_state IS 'Stores state of long-running saga workflows for orchestration and recovery';
COMMENT ON COLUMN saga_state.saga_id IS 'Unique identifier for the saga instance';
COMMENT ON COLUMN saga_state.saga_type IS 'Type of saga workflow (e.g., contract_signing, deliverable_workflow)';
COMMENT ON COLUMN saga_state.state IS 'Current state of the saga execution';
COMMENT ON COLUMN saga_state.context IS 'Saga execution context and intermediate results';
COMMENT ON COLUMN saga_state.completed_steps IS 'List of completed step names';
COMMENT ON COLUMN saga_state.current_step IS 'Currently executing or failed step';
COMMENT ON COLUMN saga_state.error IS 'Error message if saga failed';
COMMENT ON COLUMN saga_state.started_at IS 'When the saga started executing';
COMMENT ON COLUMN saga_state.completed_at IS 'When the saga completed or was compensated';
COMMENT ON COLUMN saga_state.updated_at IS 'Last update timestamp';
