"""``getOrderDetails`` enrichment: quote line items -> ``deal.productModules``.

Enrichment path, not a mandatory dependency (doc §4 "getOrderDetails enrichment contract").
Triggered only when ``PrimaryQuote@OrderNo`` exists and the workflow needs solution scope.
Failure to enrich must not block drafting: on no recognizable modules we keep the quote id
and leave ``productModules`` empty.
"""

from __future__ import annotations

from . import xml as X


def parse_order_details(xml_text: str) -> tuple[list[str], list[str]]:
    """Parse ``getOrderDetails`` XML into ``(product_modules, item_ids)``.

    Maps order line items to user-friendly module/product names, deduping repeated
    modules while preserving order. ``item_ids`` is returned so callers can keep the raw
    identifiers in logs.
    """
    root = X.parse(xml_text)
    modules: list[str] = []
    seen: set[str] = set()
    item_ids: list[str] = []

    for item in root.findall(".//OrderLine/Item"):
        item_id = X.attr(item, "ItemID")
        if item_id:
            item_ids.append(item_id)
        # Prefer a human-friendly name; fall back to product class, then the item id.
        name = (
            X.attr(item, "ItemDesc")
            or X.attr(item, "ProductLine")
            or X.attr(item, "ProductClass")
            or item_id
        )
        if name and name not in seen:
            seen.add(name)
            modules.append(name)

    return modules, item_ids


def enrich_product_modules(xml_text: str) -> list[str]:
    """Convenience wrapper returning just the deduped module names."""
    modules, _ = parse_order_details(xml_text)
    return modules
