"""Guardrails layer (doc §4 "Guardrails and policy").

Deterministic policy checks enforced in code, independent of the model:
- No auto-publish / auto-send (there is no publish/send tool; this also blocks any attempt).
- No direct LLM-authored Sterling XML (validate it came from the deterministic translator).
- Only whitelisted GitHub repos / Drive folders are valid retrieval sources.
- No ambiguous final save without explicit tracking resolution.
- No CRM writeback without explicit user confirmation.
"""

from __future__ import annotations

from ..sterling import xml as X

# Tool names that would constitute outbound actions — none are registered in v1.
FORBIDDEN_OUTBOUND_TOOLS = {"publish_post", "send_email", "post_linkedin", "crm_write"}


class PolicyViolation(Exception):
    """Raised when a guardrail is violated."""


def assert_tool_allowed(tool_name: str) -> None:
    if tool_name in FORBIDDEN_OUTBOUND_TOOLS:
        raise PolicyViolation(
            f"Outbound/auto action '{tool_name}' is not permitted — humans publish/send."
        )


def assert_source_allowed(source: str, allowlist: list[str]) -> None:
    """Only whitelisted sources are valid. Empty allowlist blocks everything."""
    if not any(source == a or source.startswith(a) for a in allowlist):
        raise PolicyViolation(f"Source '{source}' is not in the allowlist.")


def assert_tracking_resolved(tracking: dict, *, confirmed: bool) -> None:
    """No ambiguous final save: an unresolved scope requires explicit confirmation."""
    if tracking.get("requires_confirmation") and not confirmed:
        raise PolicyViolation(
            "Tracking scope is ambiguous and was not confirmed; refusing to finalize."
        )


def assert_crm_write_confirmed(confirmed: bool) -> None:
    if not confirmed:
        raise PolicyViolation("CRM writeback requires explicit user confirmation.")


def validate_manage_opportunity_xml(xml_text: str) -> None:
    """Ensure the payload is well-formed translator output, not free-form model text."""
    try:
        root = X.parse(xml_text)
    except Exception as exc:  # noqa: BLE001
        raise PolicyViolation(f"manageOpportunity XML is not well-formed: {exc}") from exc
    if X.attr(root, "DocumentType") != "0020":
        raise PolicyViolation("manageOpportunity XML missing DocumentType=0020 (not translator output).")
    action = X.attr(root, "Action")
    if action not in ("CREATE", "MODIFY"):
        raise PolicyViolation(f"manageOpportunity Action must be CREATE/MODIFY, got {action!r}.")
