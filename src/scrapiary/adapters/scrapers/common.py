from __future__ import annotations

from urllib.parse import parse_qsl, urldefrag, urlencode, urljoin, urlsplit, urlunsplit

from bs4 import Tag

TRACKING_PARAMETERS = {"fbclid", "gclid", "mc_cid", "mc_eid"}


def canonicalize_url(base_url: str, href: str) -> str:
    absolute, _fragment = urldefrag(urljoin(base_url, href))
    split = urlsplit(absolute)
    query = urlencode(
        [
            (key, value)
            for key, value in parse_qsl(split.query, keep_blank_values=True)
            if not _is_tracking_parameter(key)
        ],
        doseq=True,
    )
    return urlunsplit((split.scheme.lower(), split.netloc.lower(), split.path, query, ""))


def strip_attributes(element: Tag, base_url: str) -> None:
    for child in [element, *element.find_all(True)]:
        if child.name == "a" and isinstance(child.get("href"), str):
            child.attrs = {"href": canonicalize_url(base_url, str(child["href"]))}
        else:
            child.attrs = {}


def _is_tracking_parameter(name: str) -> bool:
    lowered = name.lower()
    return lowered.startswith("utm_") or lowered in TRACKING_PARAMETERS
