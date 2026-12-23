"""Public API for registering UI test stages and attempts."""
from .run_catalog import exploration_bindings, exploration_plan_bindings, chrome_bindings, chrome_plan_bindings, refresh_catalog, register_stage
from .stage_events import record_attempt, stage_started
