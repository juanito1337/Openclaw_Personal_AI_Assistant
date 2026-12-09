from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path
from typing import Any

from .models import PolicyDecision
from .registry import ResourceRegistry

DEFAULT_DENIED_ACTIONS = {
    "files.delete",
    "files.overwrite",
    "files.share",
    "contacts.write",
    "contacts.delete",
    "calendar.delete",
    "tasks.delete",
    "deck.card.delete",
    "deck.board.delete",
    "deck.stack.delete",
    "deck.share",
    "mail.delete",
    "mail.expunge",
    "mail.folder.delete",
    "plugins.install",
    "code.modify",
    "security.disable",
    "audit.disable",
}
DEFAULT_RELEASE_POLICY = Path(__file__).with_name("policy_defaults.toml")


class PolicyEngine:
    _MANAGED_INVOICE_REGISTER = re.compile(r"(?:^|/)(20\d{2}|21\d{2})/Rechnungen_\1\.csv$")
    def __init__(
        self,
        path: Path,
        registry: ResourceRegistry,
        *,
        defaults_path: Path | None = None,
    ) -> None:
        self.path = path
        self.registry = registry
        configured_defaults = defaults_path
        if configured_defaults is None:
            configured_defaults = Path(
                os.environ.get("OPENCLAW_POLICY_DEFAULTS_CONFIG", DEFAULT_RELEASE_POLICY)
            ).expanduser()
        self.defaults_path = Path(configured_defaults).resolve()
        self.defaults: dict[str, Any] = {}
        self.data: dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        if self.defaults_path.exists():
            with self.defaults_path.open("rb") as handle:
                self.defaults = tomllib.load(handle)
        else:
            self.defaults = {}
        if not self.path.exists():
            self.data = {}
            return
        with self.path.open("rb") as handle:
            self.data = tomllib.load(handle)

    @staticmethod
    def _path_in_roots(path: str, roots: tuple[str, ...]) -> bool:
        return bool(path) and (not roots or any(path == root or path.startswith(root + "/") for root in roots))

    def decide(self, resource_id: str, action: str, payload: dict[str, Any] | None = None) -> PolicyDecision:
        payload = payload or {}
        resource = self.registry.get(resource_id)
        if not resource.enabled:
            return PolicyDecision(False, False, "Ressource ist deaktiviert")
        permissions = resource.permissions
        active_file_access = False
        initial = getattr(self.registry, "access_snapshot", None)
        if initial is not None and initial.mode != "legacy" and resource.connector.startswith("nextcloud"):
            from .nextcloud_access import Scope, decide_access
            from .nextcloud_connection import load_access_snapshot

            snapshot = load_access_snapshot()
            domain, _, operation = action.partition(".")
            if initial.binding is None or snapshot.binding != initial.binding:
                return PolicyDecision(False, False, "policy-changed")
            if domain == "files":
                from .nextcloud_file_access import file_context

                file_operation = {"create": "create_file", "mkdir": "mkdir", "read": "read"}.get(operation)
                if (
                    not file_operation
                    or (payload.get("overwrite") and not payload.get("managed_invoice_register"))
                    or resource.kind != "file-root"
                ):
                    return PolicyDecision(False, False, "operation-not-allowed")
                try:
                    if payload.get("managed_invoice_register") or payload.get("invoice_archive"):
                        from .invoice_archive import require_archive

                        require_archive(snapshot, resource_id=resource.id, path=payload.get("path"))
                        # Archive-marked requests re-probe the bound folder and
                        # current server rights at the transport before every IO.
                        permissions = tuple(set(permissions) | {"read", "create"})
                    context = file_context(snapshot, payload.get("path"), file_operation)
                    active_file_access = True
                    if context.scope.resource_id != resource.id:
                        return PolicyDecision(False, False, "scope-unbound")
                except (PermissionError, ValueError) as exc:
                    return PolicyDecision(False, False, str(exc))
            else:
                component = {"tasks": "VTODO", "calendar": "VEVENT", "contacts": "VCARD"}.get(domain)
                if not component:
                    return PolicyDecision(False, False, "operation-not-allowed")
                permissions = resource.metadata.get("component_operations", {}).get(component, ())
                decision = decide_access(
                    snapshot, Scope(resource_id, component), operation, expected_binding=initial.binding
                )
                if not decision.allowed:
                    return PolicyDecision(False, False, decision.code)
        denied = (
            set(str(v) for v in self.defaults.get("deny", {}).get("actions", []))
            | set(str(v) for v in self.data.get("deny", {}).get("actions", []))
            | DEFAULT_DENIED_ACTIONS
        )
        if action in denied:
            return PolicyDecision(False, False, f"Aktion {action} ist durch die Sicherheitsrichtlinie verboten")
        permission = self._permission_for_action(action)
        if permission and permission not in permissions:
            return PolicyDecision(False, False, f"Ressource {resource_id} besitzt nicht die Berechtigung {permission}")

        roots = tuple(str(v).strip("/") for v in resource.metadata.get("allowed_roots", []) if str(v).strip("/"))
        if action in {"files.create", "files.mkdir"}:
            path = str(payload.get("path") or "").replace("\\", "/").strip("/")
            if not active_file_access and not self._path_in_roots(path, roots):
                return PolicyDecision(False, False, f"Zielpfad liegt ausserhalb der erlaubten Wurzeln: {path}")
            if bool(payload.get("overwrite")):
                managed_register = bool(payload.get("managed_invoice_register"))
                expected_year = str(payload.get("year") or "")
                expected_name = f"Rechnungen_{expected_year}.csv" if expected_year else ""
                if not (
                    action == "files.create"
                    and managed_register
                    and expected_year.isdigit()
                    and 2000 <= int(expected_year) <= 2100
                    and path.endswith("/" + expected_year + "/" + expected_name)
                    and self._MANAGED_INVOICE_REGISTER.search(path)
                    and str(payload.get("content_type") or "").startswith("text/csv")
                    and len(str(payload.get("sha256") or "")) == 64
                ):
                    return PolicyDecision(False, False, "Ueberschreiben bestehender Dateien ist verboten")
        if action == "files.move":
            source = str(payload.get("source") or "").replace("\\", "/").strip("/")
            destination = str(payload.get("destination") or "").replace("\\", "/").strip("/")
            if not self._path_in_roots(source, roots):
                return PolicyDecision(False, False, f"Quellpfad liegt ausserhalb der erlaubten Wurzeln: {source}")
            if not self._path_in_roots(destination, roots):
                return PolicyDecision(False, False, f"Zielpfad liegt ausserhalb der erlaubten Wurzeln: {destination}")
            if source == destination:
                return PolicyDecision(False, False, "Quelle und Ziel sind identisch")
            if bool(payload.get("overwrite")):
                return PolicyDecision(False, False, "Ueberschreiben bestehender Dateien ist verboten")

        if action.startswith("deck.card.") and not bool(payload.get("managed")):
            return PolicyDecision(False, False, "Nur vom Personal Assistant verwaltete Bestellkarten duerfen geaendert werden")
        approval_actions = (
            set(str(v) for v in self.defaults.get("approval", {}).get("actions", []))
            | set(str(v) for v in self.data.get("approval", {}).get("actions", []))
        )
        # Existing contact changes are destructive in the sense that they
        # replace selected fields. They always require the narrow explicit
        # approval path, even when an older policies.toml has not yet listed
        # contacts.update.
        requires = action in approval_actions or action in {
            "contacts.update", "calendar.update", "tasks.update", "mail.send",
        }
        return PolicyDecision(True, requires, "Aktion ist innerhalb der konfigurierten Rechte erlaubt")

    @staticmethod
    def _permission_for_action(action: str) -> str:
        mapping = {
            "files.read": "read",
            "files.create": "create",
            "files.mkdir": "create",
            "files.move": "organize",
            "contacts.read": "read",
            "contacts.create": "create",
            "contacts.update": "update",
            "calendar.read": "read",
            "calendar.create": "create",
            "calendar.update": "update",
            "tasks.read": "read",
            "tasks.create": "create",
            "tasks.update": "update",
            "deck.read": "read",
            "deck.card.create": "create",
            "deck.card.update": "update",
            "deck.card.move": "move",
            "mail.read": "read",
            "mail.move": "move",
            "mail.send": "forward",
            "settings.safe_update": "configure",
        }
        return mapping.get(action, "")
