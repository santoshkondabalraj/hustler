"""HTTP client for the IBM Sterling ``InteropHttpServlet``.

Calling convention (per the project's Sterling setup):
- Scalar control/env values go in **request headers**:
  ``YFSEnvironment.progId``, ``YFSEnvironment.userId``, ``YFSEnvironment.password``,
  ``InteropApiName``, ``ApiName``, ``IsFlow`` (``N``), ``ServiceName`` (empty).
- The XML payloads go in the **form-encoded POST body**: ``InteropApiData`` (input XML)
  and ``TemplateData`` (output template).

The client is decoupled from the database: each call produces a :class:`SterlingCall`
record (request/response payloads, status, trace id, latency) that the caller persists to
``sterling_sync_logs``. Reads/writes retry once per the doc's degraded-flow rules.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Literal

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed

from ..config import Settings, get_settings
from ..models.opportunity_context import OpportunityContentContext
from . import templates as T
from .enrich import parse_order_details
from .list_view import OpportunitySummary, parse_opportunity_list
from .read_translator import read_opportunity_details
from .write_translator import build_manage_opportunity_xml

Direction = Literal["read", "write", "enrichment", "list"]


@dataclass
class SterlingCall:
    """Observability record for one Interop call (persisted to ``sterling_sync_logs``)."""

    api_name: str
    direction: Direction
    trace_id: str
    request_payload: str
    template_data: str
    response_payload: str | None = None
    status: str = "pending"
    error_code: str | None = None
    issues: list[str] = field(default_factory=list)
    latency_ms: int | None = None


class SterlingClient:
    """Thin, deterministic client over the Interop servlet."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    # --- low-level transport -------------------------------------------------

    def _post(self, api_name: str, input_xml: str, template_xml: str) -> str:
        """POST to Sterling InteropHttpServlet with all params in form body.

        Sterling expects x-www-form-urlencoded with auth and API params in the body,
        not in headers.
        """
        @retry(
            stop=stop_after_attempt(1 + self.settings.retry_count),
            wait=wait_fixed(0.5),
            retry=retry_if_exception_type(httpx.HTTPError),
            reraise=True,
        )
        def _do() -> str:
            s = self.settings
            # All params go in the form body, not headers
            data = {
                "YFSEnvironment.progId": s.sterling_prog_id,
                "YFSEnvironment.userId": s.sterling_user,
                "YFSEnvironment.password": s.sterling_password,
                "InteropApiName": api_name,
                "ApiName": api_name,
                "IsFlow": "N",
                "ServiceName": "",
                "InteropApiData": input_xml,
                "TemplateData": template_xml,
            }
            resp = httpx.post(
                self.settings.sterling_interop_url,
                data=data,
                timeout=30.0,
            )
            resp.raise_for_status()
            return resp.text

        return _do()

    def _call(
        self, api_name: str, direction: Direction, input_xml: str, template_xml: str
    ) -> SterlingCall:
        call = SterlingCall(
            api_name=api_name,
            direction=direction,
            trace_id=uuid.uuid4().hex,
            request_payload=input_xml,
            template_data=template_xml,
        )
        try:
            call.response_payload = self._post(api_name, input_xml, template_xml)
            call.status = "ok"
        except httpx.HTTPError as exc:
            call.status = "failed"
            call.error_code = type(exc).__name__
        return call

    # --- typed operations ----------------------------------------------------

    def get_opportunity_details(
        self, opportunity_id: str, enterprise_code: str | None = None
    ) -> tuple[OpportunityContentContext | None, SterlingCall]:
        from langsmith import traceable as _traceable
        return self._get_opportunity_details_traced(opportunity_id, enterprise_code)

    @property
    def _traceable(self):
        try:
            from langsmith import traceable
            return traceable
        except ImportError:
            # No-op decorator if langsmith not available
            def noop(func):
                return func
            return noop

    def _get_opportunity_details_traced(
        self, opportunity_id: str, enterprise_code: str | None = None
    ) -> tuple[OpportunityContentContext | None, SterlingCall]:
        """Fetch opportunity details by calling getOpportunityList with Opportunity_id filter.

        Sterling's getOpportunityDetails API returns 403, so we use getOpportunityList
        with a filter instead.
        """
        ec = enterprise_code or self.settings.sterling_enterprise_code
        # Use getOpportunityList with Opportunity_id filter
        call = self._call(
            "getOpportunityList",
            "read",
            T.opportunity_list_by_id_input(opportunity_id, ec),
            T.TEMPLATE_OPPORTUNITY_DETAILS,
        )
        if call.status != "ok" or not call.response_payload:
            return None, call
        try:
            ctx, issues = read_opportunity_details(call.response_payload)
            call.issues = issues
            return ctx, call
        except Exception as exc:  # noqa: BLE001 — preserve raw XML, mark partial
            call.status = "partial"
            call.error_code = f"parse:{type(exc).__name__}"
            return None, call

    def get_opportunity_list(
        self, owner_user_id: str, enterprise_code: str | None = None
    ) -> tuple[list[OpportunitySummary], SterlingCall]:
        ec = enterprise_code or self.settings.sterling_enterprise_code
        call = self._call(
            "getOpportunityList",
            "list",
            T.opportunity_list_input(owner_user_id, ec),
            T.TEMPLATE_OPPORTUNITY_LIST,
        )
        if call.status != "ok" or not call.response_payload:
            return [], call
        try:
            return parse_opportunity_list(call.response_payload), call
        except Exception as exc:  # noqa: BLE001
            call.status = "partial"
            call.error_code = f"parse:{type(exc).__name__}"
            return [], call

    def get_order_details(
        self, order_no: str, enterprise_code: str | None = None
    ) -> tuple[list[str], SterlingCall]:
        ec = enterprise_code or self.settings.sterling_enterprise_code
        call = self._call(
            "getOrderDetails",
            "enrichment",
            T.order_details_input(order_no, ec),
            T.TEMPLATE_ORDER_DETAILS,
        )
        if call.status != "ok" or not call.response_payload:
            return [], call
        try:
            modules, item_ids = parse_order_details(call.response_payload)
            call.issues = [f"item_ids={item_ids}"] if item_ids else []
            return modules, call
        except Exception as exc:  # noqa: BLE001
            call.status = "partial"
            call.error_code = f"parse:{type(exc).__name__}"
            return [], call

    def manage_opportunity(self, ctx: OpportunityContentContext) -> SterlingCall:
        """Build ``manageOpportunity`` XML deterministically and POST it."""
        input_xml, events = build_manage_opportunity_xml(
            ctx, omit_blank=self.settings.omit_blank_xml_attributes
        )
        call = self._call(
            "manageOpportunity", "write", input_xml, T.TEMPLATE_MANAGE_OPPORTUNITY
        )
        call.issues = [
            f"truncated:{e.field}:{e.original_length}->{e.truncated_length}" for e in events
        ]
        return call
