"""What the suite runs with under the runtime's authority rules (agentic-os v0.7.0).

The fixtures' operators are in-process stubs with no external effect, so the suite declares that, by name, with a test
policy, and names the person who approves gates. Nothing here is a default of the SDK itself.
"""
from __future__ import annotations

from redevops_mission import local_principal, local_test_policy

#: lets the fixtures' in-process operators take effect; recorded in every mission log it authorises
EFFECTS = local_test_policy("mission-sdk-tests", "in-process fixture operators; no external system is touched")
#: the person the suite approves gates as
APPROVER = local_principal("sdk-test-approver")
