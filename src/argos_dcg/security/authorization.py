"""Deny-by-default server-side action authorization."""

from __future__ import annotations

from argos_dcg.domain.errors import AuthorizationError
from argos_dcg.domain.models import Action, UserIdentity

VIEWER_ACTIONS = frozenset({Action.VIEW_DASHBOARD, Action.VIEW_EVENTS, Action.VIEW_REPORTS})
OPERATOR_ACTIONS = VIEWER_ACTIONS | frozenset(
    {
        Action.EXPORT_REPORT,
        Action.REQUEST_REANALYSIS,
        Action.VIEW_OPERATIONS,
    }
)
ADMIN_ACTIONS = frozenset(Action)


class AuthorizationPolicy:
    def __init__(
        self,
        *,
        allowed_subjects: tuple[str, ...] = (),
        viewer_groups: tuple[str, ...] = ("argos-viewer",),
        operator_groups: tuple[str, ...] = ("argos-operator",),
        admin_groups: tuple[str, ...] = ("argos-admin",),
    ) -> None:
        self._allowed_subjects = frozenset(allowed_subjects)
        self._viewer_groups = frozenset(viewer_groups)
        self._operator_groups = frozenset(operator_groups)
        self._admin_groups = frozenset(admin_groups)

    def actions_for(self, identity: UserIdentity) -> frozenset[Action]:
        if self._allowed_subjects and identity.subject not in self._allowed_subjects:
            return frozenset()
        if identity.groups & self._admin_groups:
            return ADMIN_ACTIONS
        if identity.groups & self._operator_groups:
            return OPERATOR_ACTIONS
        if identity.groups & self._viewer_groups:
            return VIEWER_ACTIONS
        return frozenset()

    def require(self, identity: UserIdentity, action: Action) -> None:
        if action not in self.actions_for(identity):
            raise AuthorizationError()
