"""Deterministic XML helpers for Sterling translators.

Parsing preserves attributes and document order (doc §4 "Implementation notes"). We never
hand raw XML to the model; these helpers are plain code used only by the translators.
"""

from __future__ import annotations

from lxml import etree

# Parser that keeps attributes/text as-is and is hardened against XML entity attacks.
_PARSER = etree.XMLParser(
    resolve_entities=False,
    no_network=True,
    huge_tree=False,
    recover=False,
)


def parse(xml_text: str) -> etree._Element:
    """Parse XML text into an element tree. Raises ``etree.XMLSyntaxError`` on malformed XML."""
    return etree.fromstring(xml_text.encode("utf-8"), parser=_PARSER)


def attr(el: etree._Element | None, name: str) -> str | None:
    """Return an attribute value, normalizing missing *or* empty to ``None``.

    Sterling/Hustler convention: absent values are ``None``, never empty strings.
    """
    if el is None:
        return None
    val = el.get(name)
    if val is None:
        return None
    val = val.strip()
    return val or None


def find_first(root: etree._Element, tag: str) -> etree._Element | None:
    """Find the root element if it matches ``tag``, else the first descendant ``tag``."""
    if etree.QName(root).localname == tag:
        return root
    found = root.find(f".//{tag}")
    return found


def strip_prefix(value: str | None, prefix: str) -> tuple[str | None, bool]:
    """Strip ``prefix`` (e.g. ``"INCUMBENT:"``) from a value.

    Returns ``(stripped_value, prefix_was_present)``. A value that does not start with the
    expected prefix is returned unchanged with ``False`` so callers can log it as a
    recoverable parsing issue (doc §4).
    """
    if value is None:
        return None, False
    if value.startswith(prefix):
        return value[len(prefix):].strip() or None, True
    return value, False


def to_float(value: str | None) -> tuple[float | None, bool]:
    """Parse a float, returning ``(value, ok)``. ``ok`` is ``False`` on a parse failure."""
    if value is None:
        return None, True
    try:
        return float(value), True
    except (TypeError, ValueError):
        return None, False


def serialize(el: etree._Element) -> str:
    """Serialize an element to a UTF-8 string (no XML declaration)."""
    return etree.tostring(el, pretty_print=True, encoding="unicode")


def make_element(
    tag: str, attrs: dict[str, str | None], *, omit_blank: bool = True
) -> etree._Element:
    """Create an element, omitting blank attributes when ``omit_blank`` is set.

    Sterling rejects blank values, so by default we omit attributes whose value is
    ``None`` or empty (doc §4 "Implementation rules").
    """
    el = etree.Element(tag)
    for key, value in attrs.items():
        if value is None or (omit_blank and value == ""):
            continue
        el.set(key, value)
    return el
