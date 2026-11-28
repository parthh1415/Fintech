"""The one place the API and report get engine functions from.

Right now everything comes from hedgewise/standin/, a working prototype
engine so the API runs end to end. When Aha's audit engine and Sunny's
estimation/validation modules land, point these imports at them and run the
test suite; nothing else in the API or report should need to change.
See docs/ENGINE_INTERFACE.md for what each function must return.
"""
from .standin.audit import (  # noqa: F401
    MAP_AXES,
    SCENARIO_SHIFTS,
    AuditInputError,
    apply_change,
    assumption_map,
    audit,
    normalize,
    pick_focus,
    run,
    thresholds,
)
from .standin.estimation import window_by_id, windows  # noqa: F401
from .standin.objective import Assumptions  # noqa: F401
from .standin.validation import walk_forward  # noqa: F401

ENGINE_SOURCE = "standin"  # flip to "team" once the real modules are wired in
