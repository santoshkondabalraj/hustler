"""Per-API ``InteropApiData`` (input) builders and ``TemplateData`` (output) templates.

The ``TemplateData`` for each API must request exactly the elements/attributes that the
READ translator, enricher, and list parser map from — otherwise Sterling will not return
those fields. Input XML for reads is built here; input XML for ``manageOpportunity`` is the
output of the WRITE translator (never authored by the LLM).
"""

from __future__ import annotations

from . import xml as X

# --- Output templates (control which fields Sterling returns) ---------------

TEMPLATE_OPPORTUNITY_DETAILS = """<Opportunity OpportunityID="" EnterpriseCode="" DocumentType="" OpportunityName="" Description="" LeadOrigin="" TeamCode="" CurrencyValue="" ProbableSuccessRate="" ExpectedCloseDate="" OwnerUserID="" BuyerOrganizationCode="">
  <PrimaryQuote OrderNo=""/>
  <BuyerContactAddress FirstName="" LastName="" JobTitle="" EMailID="" DayPhone="" AddressLine1="" City="" State="" ZipCode=""/>
  <Notes>
    <Note ReasonCode="" SequenceNo="" NoteText="" ContactTime="" ContactType="" VisibleToAll="" ContactUser=""/>
  </Notes>
</Opportunity>"""

TEMPLATE_OPPORTUNITY_LIST = """<OpportunityList>
  <Opportunity OpportunityID="" EnterpriseCode="" OpportunityName="" OwnerUserID="" BuyerOrganizationCode="" CurrencyValue="" ProbableSuccessRate="" ExpectedCloseDate="" Status=""/>
</OpportunityList>"""

TEMPLATE_ORDER_DETAILS = """<OrderList>
  <Order OrderNo="" OrderHeaderKey="" EnterpriseCode="" OrderDate="">
    <OrderLines>
      <OrderLine OrderLineKey="" PrimeLineNo="" SubLineNo="">
        <Item ItemID="" ItemDesc="" ProductLine="" ProductClass="" UnitOfMeasure=""/>
      </OrderLine>
    </OrderLines>
  </Order>
</OrderList>"""

TEMPLATE_MANAGE_OPPORTUNITY = """<Opportunity OpportunityID="" EnterpriseCode="" DocumentType=""/>"""


# --- Input builders ---------------------------------------------------------


def opportunity_details_input(opportunity_id: str, enterprise_code: str) -> str:
    el = X.make_element(
        "Opportunity",
        {
            "OpportunityID": opportunity_id,
            "EnterpriseCode": enterprise_code,
            "DocumentType": "0020",
        },
    )
    return X.serialize(el).strip()


def opportunity_list_by_id_input(opportunity_id: str, enterprise_code: str) -> str:
    """Input XML for getOpportunityList filtered by OpportunityID (case-sensitive!)."""
    el = X.make_element(
        "Opportunity",
        {
            "OpportunityID": opportunity_id,  # Sterling expects OpportunityID not Opportunity_id
            "EnterpriseCode": enterprise_code,
            "DocumentType": "0020",
        },
    )
    return X.serialize(el).strip()


def opportunity_list_input(owner_user_id: str, enterprise_code: str) -> str:
    el = X.make_element(
        "Opportunity",
        {
            "OwnerUserID": owner_user_id,
            "EnterpriseCode": enterprise_code,
            "DocumentType": "0020",
        },
    )
    return X.serialize(el).strip()


def order_details_input(order_no: str, enterprise_code: str) -> str:
    el = X.make_element("Order", {"OrderNo": order_no, "EnterpriseCode": enterprise_code})
    return X.serialize(el).strip()
