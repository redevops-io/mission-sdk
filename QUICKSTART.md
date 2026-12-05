# Quickstart

Author, inspect, run, and gate a governed mission — end to end, on your laptop, with no infrastructure.

## 1. Install

The SDK depends on the ReDevOps runtime, pinned to the public `agentic-os` (see [PARITY.md](PARITY.md)):

```bash
pip install -e .                                   # resolves the pinned `agentic-os`
# export AGENTIC_OS_SRC=/path/to/agentic-os        # dev-only override against a local runtime checkout
```

## 2. Scaffold a mission

```bash
rdo mission init my_mission
# → wrote my_mission/mission.py  (a runnable fetch → process → [approval] publish starter)
```

## 3. Inspect it — no execution, no model calls

```bash
rdo mission validate my_mission/mission.py    # compiles? grants cover permissions? acyclic?
rdo mission explain  my_mission/mission.py    # the physical graph (deps, gates, side-effect/undo)
rdo mission profile  my_mission/mission.py    # EXPLAIN ANALYZE — topology + projected cost/latency/success
rdo mission simulate my_mission/mission.py    # dry-run projection vs budget
```

## 4. Run it on the local single-node profile

```bash
rdo mission run my_mission/mission.py --allow-local-effects                             # parks on the human gate and reports it
rdo mission run my_mission/mission.py --allow-local-effects --approve --approver you   # you approve the gate; the run completes
```

## Who acts, and what authorises side effects

The runtime (`agentic-os` `v0.7.0` and later) enforces two rules, and the SDK does not fill either in for you:

* **A gate is approved by a named, authenticated principal.** On the command line that is `--approver <id>`; in Python,
  `approver=` takes an `AuthenticatedPrincipal`. For the local profile, `local_principal("<id>")` issues one for the
  person running the process; it is recorded with every approval. A plain string is refused (`PrincipalRequired`).
* **A side-effecting step runs only under authority.** In production that is the owner's authority envelopes: pass the
  runtime's `AuthorityGuard` as `authority_guard=` (and `authority_key=` if envelopes are not keyed by mission id).
  Outside production, a named test policy can stand in: `--allow-local-effects`, or `test_policy=local_test_policy(name,
  reason)`. The policy is recorded in the mission log and the bundle, and refused when `AGENTIC_OS_PROFILE=production`.
  With neither, the step is refused and the run ends `failed` with `authority_denied`.

`rdo mission ci` runs under its own named test policy (`CI_POLICY` in `redevops_mission.ci`), because the runtime's CI
driver approves the declared gates itself. It is a test harness and is refused in the production profile.

## 5. Prove it — bundle, replay, gate

```bash
rdo mission bundle my_mission/mission.py --approver you --allow-local-effects --out run.json   # portable, self-verifying case bundle
rdo mission replay my_mission/mission.py run.json         # rehydrate → same terminal state (tamper-detected)
rdo mission ci     my_mission/mission.py                  # promotion gate: feasibility·budget·run·regression·replay
```

## What you just used

You authored a mission and its capabilities through **one surface** (`redevops_mission`), held **one
artifact** (a versioned `MissionProgram`), and operated it entirely through `rdo mission` — never
importing a runtime internal. The `ci` gate is what a deploy would block on. Copy any of the missions
under [`examples/`](examples/) as a starting point, and drop
[`ci-templates/github-actions.yml`](ci-templates/github-actions.yml) into `.github/workflows/` to gate
every mission in your repo.

## Durable runs (resume after a restart)

A mission parked on a human gate can outlive the process that started it. Run it on a durable event store and
pick it up later — rehydration folds the log, it does not re-run finished nodes:

```python
from redevops_mission import (
    StaticCeiling, local_principal, local_test_policy, open_event_store, pending_tasks, resume_program,
)
from redevops_mission.profiles import drive

me = local_principal("you")
EFFECTS = local_test_policy("my-local-run", "in-process operators; no external system is touched")

store = open_event_store("postgres", dsn=DSN)          # or "jsonl"/"duckdb" with path=
_, mid, m, _ = drive(PROGRAM, OPERATORS, store=store, test_policy=EFFECTS)  # → waiting_human

# later, in another process: a rebuilt mission is read-only until someone is authorised to resume it
rt, m = resume_program(PROGRAM, OPERATORS, mid, store=open_event_store("postgres", dsn=DSN), test_policy=EFFECTS,
                       resumed_by=me, ceiling=StaticCeiling({"evidence.local"}))
(task,) = pending_tasks(rt, mid)
rt.approve(mid, task["node_id"], "approve", edit={...}, principal=me)
```
