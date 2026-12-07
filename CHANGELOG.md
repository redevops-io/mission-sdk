# Changelog

No curated changelog has been kept for this repository. The history is:

- Git tags: `v0.1.0-alpha`, `v0.3.0` ... `v0.3.10`, `v0.4.0`, `v0.4.1` (there is no `v0.2.x`): <https://github.com/redevops-io/mission-sdk/tags>
- GitHub releases (`v0.1.0-alpha`, `v0.3.8`, `v0.4.0`, `v0.4.1`): <https://github.com/redevops-io/mission-sdk/releases>
- Per-release commits: `git log --oneline v0.3.7..v0.3.8`, and so on.
- Version and runtime pins per release: [COMPATIBILITY.md](COMPATIBILITY.md).

## 0.4.1

- Pin kernel `agentic-os` to `v0.8.0` (was `v0.7.0`). Nothing in the SDK's own API changed; the 55 tests pass on it
  unchanged. The runtime adds `POST /missions/<id>/resume` for a mission rebuilt after a restart, and reads its managed
  secrets from the secret store before the environment (see the agentic-os v0.8.0 release notes).

## 0.4.0

- Pin kernel `agentic-os` to `v0.7.0` (was `v0.4.3`). Its authority rules now reach the SDK's API, so this release changes
  what callers pass (incompatible; upgrade table in [COMPATIBILITY.md](COMPATIBILITY.md#upgrading-from-03x-to-040)):
  - Approving a gate names an authenticated principal: `approver=` on `run_program`, `drive` and `export_bundle`,
    `principal=` on `rt.approve`. A waiting gate with no approver raises `PrincipalRequired`; the SDK never picks an
    identity. `local_principal("<id>")` issues one for the person running the local profile (refused in production).
  - A side-effecting step needs authority: `authority_guard=` (with optional `authority_key=`) passes the owner's
    envelopes to the runtime; outside production `test_policy=` takes a named `AuthorityTestPolicy`
    (`local_test_policy(name, reason)`). Without either the step is refused (`authority_denied`).
  - `resume_program` restores a mission read-only unless `resumed_by=` and `ceiling=` record a resume grant.
  - `mission_ci` runs under the named test policy `CI_POLICY` (the runtime's CI driver approves without a person);
    a caller can pass its own `test_policy=`.
  - CLI: `rdo mission run --approve` needs `--approver <id>`; `run`, `bundle` and `verify` take `--approver` and
    `--allow-local-effects`. `bundle` and `verify` approve only when `--approver` is given.
- New exports: `local_principal`, `local_test_policy`, `AuthenticatedPrincipal`, `AuthorityTestPolicy`,
  `PrincipalRequired`, `StaticCeiling` (module `redevops_mission.authority`).

## 0.3.10

- Pin kernel `agentic-os` to `v0.4.3` (was `v0.4.2`): the kernel release with plan-bound cockpit approvals and the explicit-profile rule for packaged deployments. Nothing in the SDK's own API changed.

## 0.3.9

- Pin kernel `agentic-os` to `v0.4.2` (was `v0.3.39`, which predates the kernel's 0.4.0 security fixes). The suite, both quickstart examples and
  `rdo doctor` pass unchanged. The 0.4 kernel prints a notice on stderr when `AGENTIC_OS_PROFILE` is unset (it runs as `development`, where
  authority is not enforced); set `AGENTIC_OS_PROFILE=production` for anything that acts on real systems.
- **Fixed: `verify_bundle` passed a bundle whose recorded `state` and `outcome` had been edited.** The digest covered the events only (and kept
  64 bits of the hash), and success was read from the `state` field. A run that stopped at its approval gate could be relabelled `succeeded`
  and still verify. Bundles are now schema `0.2`: the digest is a full SHA-256 over goal, state, outcome, events, steps, source and origin, and
  verify and replay also require the recorded state to be the one the event log ends in. Schema `0.1` bundles still load; their digest is
  reported as covering events only, and the event-log check applies to them too.

## 0.3.8

- Pin kernel `agentic-os` to `v0.3.39` (was `v0.3.31`) so a consumer pinning the current kernel resolves without `--no-deps`.
- Docs: README first screen, STATUS, CONTRIBUTING, verified quickstart, evidence cards, docs check; example
  `examples/02_governed_quickstart`.
