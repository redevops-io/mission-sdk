"""Who acts on a mission, and what authorises its side effects.

The runtime (`agentic-os` from `v0.7.0`) enforces two rules the SDK passes through unchanged:

* **An operator action names an authenticated principal.** Approving, rejecting or resuming a mission takes an
  ``AuthenticatedPrincipal`` produced by an authentication layer. A free-text name is refused (``PrincipalRequired``).
* **A side-effecting step runs only under authority.** Either the owner's authority envelope covers it (an
  ``AuthorityGuard`` the caller configured), or, outside the production profile, an explicit, named
  ``AuthorityTestPolicy`` lists it. With neither, the step is refused (``authority_denied``) and the mission fails.

The SDK never chooses an identity or a policy on the caller's behalf. This module gives the local profile the two
explicit building blocks it needs:

* :func:`local_principal` — the identity of the person running the local profile in this process;
* :func:`local_test_policy` — a named policy that lets the program's own in-process operators take effect.

Both are refused in the production profile (``AGENTIC_OS_PROFILE=production``): there, pass the principal your
authentication layer produced and an ``AuthorityGuard`` holding the owner's envelopes.
"""
from __future__ import annotations

from ._bootstrap import ensure_runtime

ensure_runtime()

from agentic_os.evidence_query.authz import StaticCeiling  # noqa: E402
from agentic_os.mission.authority_policy import AuthorityTestPolicy  # noqa: E402
from agentic_os.mission.principal import (  # noqa: E402
    AuthenticatedPrincipal, PrincipalError, PrincipalRequired, default_issuer,
)
from agentic_os.mission.profile import is_production  # noqa: E402
from agentic_os.overlays import Principal  # noqa: E402

#: the ``method`` recorded for a principal issued by :func:`local_principal`
LOCAL_METHOD = "sdk-local"

__all__ = [
    "AuthenticatedPrincipal", "AuthorityTestPolicy", "LOCAL_METHOD", "PrincipalError", "PrincipalRequired",
    "StaticCeiling", "local_principal", "local_test_policy", "require_principal",
]


def local_principal(principal_id: str, *, tenant: str = "default", roles: tuple[str, ...] = ()) -> AuthenticatedPrincipal:
    """The identity of the person running the local profile, issued by this process's authentication layer.

    Use it where the operating-system user at the terminal is the one deciding (the ``rdo`` CLI, a local script, a
    test). It is recorded with ``method="sdk-local"`` in every approval it makes. ``principal_id`` is required and is
    never filled in for you. Refused in the production profile, where the principal must come from a real
    authentication layer."""
    if is_production():
        raise PrincipalError("local_principal: the production profile takes the principal from its authentication layer, "
                             "not from a name given to the SDK")
    if not str(principal_id or "").strip():
        raise PrincipalRequired("local_principal: say who is acting (a non-empty principal id)")
    return default_issuer().issue(Principal(str(principal_id), "user", tuple(roles), tenant), method=LOCAL_METHOD)


def local_test_policy(name: str, reason: str) -> AuthorityTestPolicy:
    """A named policy that lets every capability of the program's own operators take effect, with no envelope.

    The runtime records the policy (name, reason, digest) in the mission log and in its receipt, and refuses it in the
    production profile. It does not approve anything: approval gates still park until a principal approves them."""
    return AuthorityTestPolicy.allow_all(name, reason, anonymous_operators=False)


def require_principal(principal, *, action: str) -> AuthenticatedPrincipal:
    """Check, before the runtime is touched, that a caller who asked for ``action`` said who is acting."""
    if principal is None:
        raise PrincipalRequired(f"{action}: pass the authenticated principal who decides (for the local profile: "
                                "redevops_mission.local_principal('<who>'))")
    if not isinstance(principal, AuthenticatedPrincipal):
        raise PrincipalRequired(f"{action}: an AuthenticatedPrincipal is required, not {type(principal).__name__}")
    return principal
