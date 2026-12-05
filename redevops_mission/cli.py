"""`rdo mission …` — the Mission DevOps CLI.

M0 verbs: `validate` and `explain`. Both load a *mission module* (a `.py` file exposing `PROGRAM`
— a `MissionProgram` — and `OPERATORS` — a list of `Operator`s) and operate on it read-only.

    rdo mission validate examples/revenue_rescue/mission.py
    rdo mission explain  examples/revenue_rescue/mission.py

Verbs that execute (`run`, `bundle`, `verify`) follow the runtime's authority rules: a gate is approved only by the
person named with `--approver`, and the program's side-effecting steps take effect only with `--allow-local-effects`
(a named test policy, recorded in the mission log and refused in the production profile).
"""
from __future__ import annotations

import argparse
import importlib.util
import sys

from .api import explain, profile, simulate, validate
from .authority import local_principal, local_test_policy
from ._compile import CompileError
from .bundle import CaseBundle, diff_bundles, diff_text, export_bundle, replay_bundle, verify_bundle
from .ci import mission_ci
from .profiles import run_program
from .scaffold import init_mission


def _load_module(path: str):
    spec = importlib.util.spec_from_file_location("_rdo_mission_module", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load mission module: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "PROGRAM") or not hasattr(mod, "OPERATORS"):
        raise SystemExit(
            f"{path} must expose PROGRAM (a MissionProgram) and OPERATORS (a list of Operator)"
        )
    return mod.PROGRAM, mod.OPERATORS


def _cmd_validate(args) -> int:
    program, operators = _load_module(args.target)
    report = validate(program, operators)
    print(report.to_text())
    return 0 if report.passed else 1


def _cmd_explain(args) -> int:
    program, operators = _load_module(args.target)
    try:
        print(explain(program, operators).to_text())
    except CompileError as e:
        print(f"explain: cannot compile — {e}\n(run `rdo mission validate` for the full report)")
        return 1
    return 0


def _cmd_simulate(args) -> int:
    program, operators = _load_module(args.target)
    try:
        report = simulate(program, operators)
    except CompileError as e:
        print(f"simulate: cannot compile — {e}\n(run `rdo mission validate` for the full report)")
        return 1
    print(report.to_text())
    return 0 if report.within_budget else 1


def _cmd_profile(args) -> int:
    program, operators = _load_module(args.target)
    try:
        print(profile(program, operators).to_text())
    except CompileError as e:
        print(f"profile: cannot compile — {e}\n(run `rdo mission validate` for the full report)")
        return 1
    return 0


def _local_authority(args, verb: str) -> dict:
    """The approver and the side-effect policy a local verb runs with: only what the command line named."""
    kw: dict = {}
    if getattr(args, "approver", None):
        kw["approver"] = local_principal(args.approver)
    if getattr(args, "allow_local_effects", False):
        kw["test_policy"] = local_test_policy(
            "rdo-local", f"rdo mission {verb}: the program's own in-process operators on the local profile")
    return kw


def _effects_hint(state: str, outcome) -> None:
    if state == "failed" and isinstance(outcome, dict) and outcome.get("blocked") == "authority_denied":
        print("  hint: a side-effecting step had no authority; on the local profile pass --allow-local-effects")


def _cmd_run(args) -> int:
    if args.approve and not args.approver:
        print("run: --approve needs --approver <id> (the person who approves the gates)")
        return 1
    program, operators = _load_module(args.target)
    result = run_program(program, operators, approve=args.approve, ledger_path=args.ledger,
                         secure=getattr(args, "secure", False), **_local_authority(args, "run"))
    print(result.to_text())
    _effects_hint(result.state, result.outcome)
    if result.succeeded:
        return 0
    return 2 if result.state == "waiting_human" else 1


def _cmd_bundle(args) -> int:
    program, operators = _load_module(args.target)
    bundle = export_bundle(program, operators, approve=bool(args.approver), **_local_authority(args, "bundle"))
    _effects_hint(bundle.state, bundle.outcome)
    if args.out:
        with open(args.out, "w") as f:
            f.write(bundle.to_json())
        print(f"bundle: wrote {len(bundle.events)} events → {args.out}  (state={bundle.state}, digest={bundle.digest})")
    else:
        print(bundle.to_json())
    return 0


def _cmd_replay(args) -> int:
    _, operators = _load_module(args.target)
    with open(args.bundle) as f:
        bundle = CaseBundle.from_json(f.read())
    result = replay_bundle(bundle, operators)
    print(result.to_text())
    return 0 if result.consistent else 1


def _cmd_diff(args) -> int:
    with open(args.a) as f:
        a = CaseBundle.from_json(f.read())
    with open(args.b) as f:
        b = CaseBundle.from_json(f.read())
    print(diff_text(diff_bundles(a, b)))
    return 0


def _cmd_ci(args) -> int:
    program, operators = _load_module(args.target)
    result = mission_ci(program, operators)
    print(result.to_text())
    return 0 if result.passed else 1


def _cmd_init(args) -> int:
    try:
        path = init_mission(args.name, args.dir)
    except (ValueError, FileExistsError) as e:
        print(f"init: {e}")
        return 1
    print(f"init: wrote {path}\n"
          f"  next:  rdo mission validate {path}\n"
          f"         rdo mission run      {path} --approve --approver <you> --allow-local-effects")
    return 0


def _cmd_verify(args) -> int:
    program, operators = _load_module(args.target)
    bundle = export_bundle(program, operators, approve=bool(args.approver), **_local_authority(args, "verify"))
    _effects_hint(bundle.state, bundle.outcome)
    report = verify_bundle(bundle)
    print(report.to_text())
    return 0 if report.succeeded and report.integrity_ok else 1


def _cmd_doctor(args) -> int:
    """Environment diagnostic: versions + whether a basic mission actually executes. Prints a checklist and
    returns 0 iff every check passes — the fastest way for a human or coding agent to confirm the install."""
    import platform

    rows: list[tuple[str, str, bool]] = []

    from . import __version__ as sdk_ver
    rows.append(("mission-sdk", sdk_ver, True))
    py = platform.python_version()
    rows.append(("python", py, sys.version_info[:2] >= (3, 10)))

    runtime_ok = False
    try:
        import agentic_os  # noqa: PLC0415
        rows.append(("agentic-os", getattr(agentic_os, "__version__", "installed"), True))
        runtime_ok = True
    except Exception as e:  # noqa: BLE001
        rows.append(("agentic-os", f"NOT importable ({type(e).__name__})", False))

    mission_ok = False
    if runtime_ok:
        try:
            from .authoring import Operator, capability, step, template  # noqa: PLC0415,F401
            from .profiles import run_program  # noqa: PLC0415
            from .program import MissionProgram  # noqa: PLC0415

            @template("doctor_check")
            def _doctor_check(mission_id):
                return [step("ok", need="confirm the runtime executes a minimal mission")]

            ops = [Operator("doctor", [capability("doctor.ok", handler=lambda i: {"ok": True},
                                                  provides=["ok"])])]
            prog = MissionProgram.from_template("doctor_check", goal="self-check", grants=[])
            mission_ok = run_program(prog, ops).succeeded
        except Exception as e:  # noqa: BLE001
            rows.append(("minimal mission", f"FAILED ({type(e).__name__})", False))
    rows.append(("minimal mission", "runs" if mission_ok else "not run", mission_ok))

    print("ReDevOps Mission SDK — doctor\n")
    ok_all = True
    for name, value, ok in rows:
        ok_all = ok_all and ok
        print(f"  {name:<18} {value:<28} {'OK' if ok else 'FAIL'}")
    print("\n" + ("All checks passed — the SDK is ready." if ok_all else
                  "Some checks failed. If agentic-os is not importable, run `pip install -e .` (or set "
                  "AGENTIC_OS_SRC to a runtime checkout for development)."))
    return 0 if ok_all else 1


def _add_authority_args(p) -> None:
    p.add_argument("--approver", metavar="ID", default=None,
                   help="the person who approves human gates (recorded with each approval); "
                        "without it a gate stays waiting (run, bundle and verify approve only when it is given)")
    p.add_argument("--allow-local-effects", action="store_true",
                   help="let the program's own operators take side effects under a named local test policy "
                        "(recorded in the mission log; refused when AGENTIC_OS_PROFILE=production)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rdo", description="ReDevOps developer CLI")
    groups = parser.add_subparsers(dest="group", required=True)

    doctor = groups.add_parser("doctor", help="check the environment: versions + a live minimal-mission run")
    doctor.set_defaults(_fn=_cmd_doctor)

    mission = groups.add_parser("mission", help="author, inspect, and operate missions")
    verbs = mission.add_subparsers(dest="verb", required=True)

    TARGET = "path to a mission module (.py exposing PROGRAM + OPERATORS)"

    # read-only + run verbs, all taking a single mission-module target
    for verb, fn, helptext in (
        ("validate", _cmd_validate, "static + compile checks on a mission module"),
        ("explain", _cmd_explain, "render the compiled physical graph"),
        ("profile", _cmd_profile, "EXPLAIN ANALYZE — topology + projected cost/latency/success"),
        ("simulate", _cmd_simulate, "dry-run projection (no execution, no model calls)"),
        ("run", _cmd_run, "execute on the local single-node profile"),
        ("verify", _cmd_verify, "run + report what the runtime verified (success, integrity, stages)"),
        ("ci", _cmd_ci, "promotion gate: feasibility · budget · run · regression · replay"),
    ):
        p = verbs.add_parser(verb, help=helptext)
        p.add_argument("target", help=TARGET)
        if verb in ("run", "verify"):
            _add_authority_args(p)
        if verb == "run":
            p.add_argument("--approve", action="store_true",
                           help="approve human gates as --approver and drive to completion")
            p.add_argument("--ledger", metavar="PATH", default=None,
                           help="persist the event ledger to an append-only file (default: in-memory)")
            p.add_argument("--secure", action="store_true",
                           help="wire the v0.3.x runtime security plane (boundary telemetry → trajectory "
                                "→ disposition/containment) from the capabilities' declared surface")
        p.set_defaults(_fn=fn)

    pb = verbs.add_parser("bundle", help="run + export a portable, self-verifying case bundle")
    pb.add_argument("target", help=TARGET)
    pb.add_argument("--out", metavar="PATH", default=None, help="write the bundle JSON here (default: stdout)")
    _add_authority_args(pb)
    pb.set_defaults(_fn=_cmd_bundle)

    pr = verbs.add_parser("replay", help="rebuild a run from its bundle and confirm the terminal state")
    pr.add_argument("target", help=TARGET)
    pr.add_argument("bundle", help="path to a case bundle JSON")
    pr.set_defaults(_fn=_cmd_replay)

    pd = verbs.add_parser("diff", help="structural diff of two case bundles")
    pd.add_argument("a", help="case bundle JSON")
    pd.add_argument("b", help="case bundle JSON")
    pd.set_defaults(_fn=_cmd_diff)

    pi = verbs.add_parser("init", help="scaffold a runnable starter mission")
    pi.add_argument("name", help="mission name (a valid Python identifier)")
    pi.add_argument("--dir", default=".", help="directory to create the mission project in (default: .)")
    pi.set_defaults(_fn=_cmd_init)

    args = parser.parse_args(argv)
    return args._fn(args)


if __name__ == "__main__":
    sys.exit(main())
