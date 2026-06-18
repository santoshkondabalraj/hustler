"""Guardrail policy tests."""

from __future__ import annotations

import pytest

from hustler.guardrails.policy import (
    PolicyViolation,
    assert_crm_write_confirmed,
    assert_source_allowed,
    assert_tool_allowed,
    assert_tracking_resolved,
    validate_manage_opportunity_xml,
)
from hustler.models.opportunity_context import Deal, OpportunityContentContext
from hustler.sterling.write_translator import build_manage_opportunity_xml


def test_no_outbound_tools_allowed():
    with pytest.raises(PolicyViolation):
        assert_tool_allowed("publish_post")
    with pytest.raises(PolicyViolation):
        assert_tool_allowed("send_email")
    assert_tool_allowed("search_product_knowledge")  # fine


def test_source_allowlist():
    with pytest.raises(PolicyViolation):
        assert_source_allowed("github.com/evil/repo", ["github.com/plantrix"])
    assert_source_allowed("github.com/plantrix/docs", ["github.com/plantrix"])


def test_tracking_must_be_resolved_or_confirmed():
    with pytest.raises(PolicyViolation):
        assert_tracking_resolved({"requires_confirmation": True}, confirmed=False)
    assert_tracking_resolved({"requires_confirmation": True}, confirmed=True)
    assert_tracking_resolved({"requires_confirmation": False}, confirmed=False)


def test_crm_write_requires_confirmation():
    with pytest.raises(PolicyViolation):
        assert_crm_write_confirmed(False)
    assert_crm_write_confirmed(True)


def test_validate_translator_xml_accepts_real_output_rejects_freeform():
    ctx = OpportunityContentContext(
        opportunityId="O1", enterpriseCode="Aurora", action="MODIFY",
        deal=Deal(painPoint="p"),
    )
    xml_text, _ = build_manage_opportunity_xml(ctx)
    validate_manage_opportunity_xml(xml_text)  # ok

    with pytest.raises(PolicyViolation):
        validate_manage_opportunity_xml("<Opportunity Action='MODIFY'/>")  # no DocumentType
    with pytest.raises(PolicyViolation):
        validate_manage_opportunity_xml("not xml at all")
