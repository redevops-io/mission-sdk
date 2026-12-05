"""The runtime's authority rules, as the SDK passes them through (agentic-os v0.7.0).

A gate is approved only by a named, authenticated principal; a side-effecting step runs only under an envelope or an
explicit test policy; the SDK supplies neither on its own.
"""
from __future__ import annotations

import importlib.util
import os

import pytest

from redevops_mission import (
    MissionStep, MissionProgram, Operator, PrincipalRequired, StaticCeiling, capability, local_principal,
    local_test_policy, open_event_store, pending_tasks, resume_program, run_program,
)
from redevops_mission.cli import main as rdo
from redevops_mission.profiles import drive

from _authority import APPROVER, EFFECTS

HERE = os.path.dirname(os.path.abspath(__file__))
REVENUE_RESCUE = os.path.join(HERE, os.pardir, "examples", "revenue_rescue", "mission.py")


def _revenue_rescue():
    spec = importlib.util.spec_from_file_location("_ex_rr_auth", REVENUE_RESCUE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _types(rt, mid):
    return [e["type"] for e in rt.repo.timeline(mid)]


def test_a_side_effect_without_authority_is_refused_not_defaulted():
    m = _revenue_rescue()
    r = run_program(m.PROGRAM, m.OPERATORS, approve=True, approver=APPROVER)     # no test_policy, no envelope
    assert r.state == "failed" and r.outcome["blocked"] == "authority_denied"


def test_a_waiting_gate_needs_a_named_approver():
    m = _revenue_rescue()
    with pytest.raises(PrincipalRequired):
        run_program(m.PROGRAM, m.OPERATORS, approve=True, test_policy=EFFECTS)
    with pytest.raises(PrincipalRequired):
        run_program(m.PROGRAM, m.OPERATORS, approve=True, approver="alice", test_policy=EFFECTS)   # a name is not an identity


def test_the_approval_records_who_approved_and_the_policy_is_on_the_record():
    m = _revenue_rescue()
    rt, mid, mission, n = drive(m.PROGRAM, m.OPERATORS, approve=True, approver=local_principal("alice"),
                                test_policy=EFFECTS)
    assert mission.state.value == "succeeded" and n == 1
    granted = [e["payload"] for e in rt.repo.timeline(mid) if e["type"] == "ApprovalGranted"]
    assert granted and granted[0]["approver"] == "alice"
    assert "TestPolicyActive" in _types(rt, mid)


def test_local_identity_and_policy_are_refused_in_production(monkeypatch):
    m = _revenue_rescue()                      # built first: a production Operator also needs a durable replay store
    monkeypatch.setenv("AGENTIC_OS_PROFILE", "production")
    with pytest.raises(PermissionError):
        local_principal("alice")
    with pytest.raises(Exception, match="production"):
        run_program(m.PROGRAM, m.OPERATORS, test_policy=local_test_policy("p", "r"))


def test_a_resumed_mission_is_read_only_without_a_resume_grant(tmp_path):
    program = MissionProgram(name="auth_resume_fixture", goal="g", grants=["sim:write"], steps=[
        MissionStep("asked", "ask"), MissionStep("collected", "collect", after=["asked"])])
    ops = [Operator("fx", [capability("fx.ask", handler=lambda i: {"q": 1}, provides=["asked"]),
                           capability("fx.collect", handler=lambda i: {"a": 1}, provides=["collected"],
                                      approval_required=True)])]
    path = str(tmp_path / "ledger.ndjson")
    _, mid, m, _ = drive(program, ops, store=open_event_store("jsonl", path=path), test_policy=EFFECTS)
    assert m.state.value == "waiting_human"
    rt, _ = resume_program(program, ops, mid, store=open_event_store("jsonl", path=path), test_policy=EFFECTS)
    (task,) = pending_tasks(rt, mid)
    with pytest.raises(PermissionError):
        rt.approve(mid, task["node_id"], "approve", principal=APPROVER)
    rt, _ = resume_program(program, ops, mid, store=open_event_store("jsonl", path=path), test_policy=EFFECTS,
                           resumed_by=APPROVER, ceiling=StaticCeiling({"evidence.local"}))
    assert rt.approve(mid, task["node_id"], "approve", principal=APPROVER).state.value == "succeeded"


def test_cli_run_names_the_approver_and_the_local_policy(capsys):
    assert rdo(["mission", "run", REVENUE_RESCUE, "--approve"]) == 1                          # who approves?
    assert rdo(["mission", "run", REVENUE_RESCUE, "--approve", "--approver", "alice"]) == 1   # side effects refused
    assert "--allow-local-effects" in capsys.readouterr().out
    assert rdo(["mission", "run", REVENUE_RESCUE, "--approve", "--approver", "alice", "--allow-local-effects"]) == 0
