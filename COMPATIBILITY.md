# Compatibility matrix

The version of `redevops-mission` (mission-sdk) that you install pins the ReDevOps Runtime it drives. This
page is the human-readable matrix; `rdo doctor` reports what is **actually installed** and whether it works.

| Component | This release | Notes |
|---|---|---|
| **mission-sdk** (`redevops-mission`) | `0.4.1` | this repo — the public SDK boundary |
| Python | `>= 3.11` | `requires-python` in `pyproject.toml` |
| `agentic-os` | pinned at tag `v0.8.0` (`pyproject.toml`; the agentic-os release of 2026-12-06; `v0.4.0` of this SDK pinned `v0.7.0`, `v0.3.10` pinned `v0.4.3`; from `v0.4.0` the SDK follows the runtime's authority rules, see the changelog) | hard dependency — the Mission execution/replay/governance engine, resolved from git by `pip install` |
| `runtime-contracts` | `>= 0.3` (not enforced by this SDK's `pyproject.toml`) | canonical contracts (pulled transitively where used) |
| `context-runtime` | not enforced | context/optimization capabilities (optional at runtime). Its `__version__` is `0.1.0`; tags `v0.1.0`, `v0.2.0`, `v0.3.0` and `wN` exist, so a numeric minimum is ambiguous. |
| `discovery-runtime` | `v0.1.x` line | discovery/intent/evidence (optional at runtime). Its real line is `v0.1.x`; tags `v0.3.0` and `v0.4.0` are superseded strays (see that repo's README), so do not pin by numeric minimum. |
| `redevops-rag` | not enforced | retrieval capabilities (optional at runtime) |

Only `agentic-os` is a **hard** dependency of the default install; the sibling runtimes are pulled in when a
capability actually uses them. The pins move together each `mission-sdk` release (see [Release
discipline](#release-discipline)).

## Check your install

```bash
rdo doctor
```

Reports the installed component versions, whether the runtime imports, and whether a basic mission executes
— the fastest way to confirm an environment is benchmark-ready. Example output:

```text
mission-sdk        0.4.1                        OK
python             3.12.14                      OK
agentic-os         0.8.0                        OK
minimal mission    runs                         OK
```

## Upgrading from 0.3.x to 0.4.0

`0.4.0` pins `agentic-os` `v0.7.0`, whose authority rules change what a caller of the SDK must say. Code written for
`0.3.x` keeps importing; what changes is what it has to pass:

| Before (0.3.x) | From 0.4.0 |
|---|---|
| `run_program(..., approve=True)` approved gates silently | also pass `approver=` (an `AuthenticatedPrincipal`; for the local profile `local_principal("<id>")`). A waiting gate with no approver raises `PrincipalRequired`. Same for `drive` and `export_bundle` (which approves by default). |
| a side-effecting step ran on the local profile without authority | pass `authority_guard=` (the owner's envelopes) or, outside production, `test_policy=` (`local_test_policy(name, reason)`). Without either the step is refused and the run ends `failed`, `outcome["blocked"] == "authority_denied"`. |
| `resume_program(...)` returned a mission you could approve | the rebuilt mission is read-only until a resume grant: pass `resumed_by=` and `ceiling=` (for the local profile `StaticCeiling({"evidence.local"})`), then `rt.approve(..., principal=...)`. |
| `rt.approve(mid, node, "approve")` | `rt.approve(mid, node, "approve", principal=...)` |
| `rdo mission run --approve` | `rdo mission run --approve --approver <id> --allow-local-effects` |
| `rdo mission bundle` / `verify` approved gates | they approve only with `--approver <id>`; add `--allow-local-effects` for side-effecting steps |
| `mission_ci(...)` | unchanged call; it runs under the named test policy `CI_POLICY` (refused in the production profile) |

## Optional extras

```bash
# redevops-mission is not on PyPI; install extras from the git tag (or `pip install -e ".[langgraph]"` in a clone)
pip install "redevops-mission[langgraph] @ git+https://github.com/redevops-io/mission-sdk.git@v0.4.1"   # LangGraph deps
pip install "redevops-mission[langchain] @ git+https://github.com/redevops-io/mission-sdk.git@v0.4.1"   # LangChain deps
pip install "redevops-mission[telemetry] @ git+https://github.com/redevops-io/mission-sdk.git@v0.4.1"   # telemetry bridges
pip install "redevops-mission[full] @ git+https://github.com/redevops-io/mission-sdk.git@v0.4.1"        # everything above
```

The default install needs **no provider key and no extra** to run
`examples/00_minimal/main.py`.

## Release discipline

Each `mission-sdk` release: pins compatible runtime versions · runs the full public example suite ·
runs the clean-install test · validates all docs commands and links · runs the tenant-isolation regression ·
publishes a changelog · updates this matrix · tags · and verifies the install. (No package index is used: nothing is published to PyPI.)
See the plan's §28.
