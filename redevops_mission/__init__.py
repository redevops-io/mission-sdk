"""redevops_mission — the Mission SDK.

The curated public boundary over the ReDevOps Mission Runtime. A developer authors a mission and its
capabilities with the DSL, holds one artifact (`MissionProgram`), and operates it through this package
and the `rdo mission` CLI — never importing `agentic_os.mission.*` directly.

M0 surface: authoring (`template`, `step`, `capability`, `Operator`), the `MissionProgram` artifact,
and the two read-only verbs `validate` and `explain`.
"""
from __future__ import annotations

from .api import (
    Explanation, ProfileReport, SimReport, ValidateReport, explain, profile, simulate, validate,
)
from .authoring import Operator, capability, step, template
from .authority import (
    AuthenticatedPrincipal, AuthorityTestPolicy, PrincipalRequired, StaticCeiling, local_principal, local_test_policy,
)
from .bundle import (
    CaseBundle, ReplayResult, VerifyReport, diff_bundles, export_bundle, replay_bundle, verify_bundle,
)
from .ci import CIResult, mission_ci
from .adapters import open_event_store
from .profiles import RunResult, pending_tasks, resume_program, run_program
from .program import MissionProgram, MissionProposal, MissionStep
from .scaffold import init_mission

__version__ = "0.4.0"

__all__ = [
    "template", "step", "capability", "Operator",
    "MissionProgram", "MissionProposal", "MissionStep",
    "validate", "explain", "simulate", "profile", "run_program", "resume_program", "pending_tasks",
    "open_event_store",
    "export_bundle", "replay_bundle", "diff_bundles", "verify_bundle",
    "mission_ci", "init_mission",
    "local_principal", "local_test_policy", "AuthenticatedPrincipal", "AuthorityTestPolicy", "PrincipalRequired",
    "StaticCeiling",
    "ValidateReport", "Explanation", "SimReport", "ProfileReport", "RunResult",
    "CaseBundle", "ReplayResult", "VerifyReport", "CIResult",
]
