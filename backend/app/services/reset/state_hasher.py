"""Deterministic state hashing (A2 5.3). No timestamps, random order, or volatile attributes may change a hash."""
from __future__ import annotations

import hashlib
import json
import re

from lxml import html as lhtml
from sqlalchemy import MetaData, Table, select
from sqlalchemy.engine import Engine

VOLATILE_ATTRS = {"nonce", "csrf", "data-csrf", "data-timestamp", "data-time", "data-request-id", "integrity"}
VOLATILE_INPUT_NAMES = re.compile(r"csrf|token|nonce|timestamp", re.I)
DEFAULT_VOLATILE_COLUMNS = {"created_at", "updated_at", "last_login", "last_seen", "timestamp"}


def sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def _canon(v):
    if isinstance(v, float):
        return round(v, 9)
    if isinstance(v, bytes):
        return v.hex()
    return v


def hash_tables(engine: Engine, tables: list[str], volatile_columns: set[str] | None = None) -> dict[str, str]:
    """Hash each table: columns sorted, volatile columns dropped, rows sorted canonically."""
    vol = DEFAULT_VOLATILE_COLUMNS | (volatile_columns or set())
    meta = MetaData()
    out: dict[str, str] = {}
    with engine.connect() as c:
        for name in sorted(tables):
            t = Table(name, meta, autoload_with=engine)
            cols = sorted(col.name for col in t.columns if col.name not in vol)
            rows = c.execute(select(*[t.c[x] for x in cols])).all()
            canon = sorted(json.dumps([_canon(v) for v in r], sort_keys=True, default=str) for r in rows)
            out[name] = sha({"columns": cols, "rows": canon})
    return out


_CACHE_BUSTER = re.compile(r"([?&])(?:v|ver|version|t|ts|_|cb|cachebust|cache|build|timestamp)=[\w.\-]+(&?)", re.I)


def strip_cache_busters(value: str) -> str:
    """Remove asset cache-buster query params (e.g. Next.js dev ?v=1795875367872) so they cannot change the hash.
    Real query parameters (page, id, ...) are kept:  a?v=1&x=2 -> a?x=2 ;  a?v=1 -> a ."""
    prev = None
    while prev != value:
        prev = value
        value = _CACHE_BUSTER.sub(lambda m: m.group(1) if m.group(2) else "", value)
    return value.rstrip("?&")


def normalize_dom(html: str, extra_volatile_attrs: set[str] | None = None) -> str:
    """Parse + canonicalise: drop scripts/styles/comments, volatile attrs, our own data-rl* attrs; sort attrs; collapse whitespace."""
    vol = VOLATILE_ATTRS | (extra_volatile_attrs or set())
    root = lhtml.fromstring(html)
    for bad in root.xpath("//script|//style|//noscript|//comment()"):
        bad.getparent().remove(bad)
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        if el.tag == "input" and VOLATILE_INPUT_NAMES.search(el.get("name", "") + el.get("id", "")):
            el.attrib.pop("value", None)
        for a in list(el.attrib):
            if a in vol or a.startswith("data-rl") or a == "style" and "outline" in el.get(a, ""):
                del el.attrib[a]
            elif "?" in el.get(a, ""):
                el.set(a, strip_cache_busters(el.get(a)))
    parts: list[str] = []

    def walk(el):
        if not isinstance(el.tag, str):
            return
        attrs = ",".join(f'{k}="{v}"' for k, v in sorted(el.attrib.items()))
        parts.append(f"<{el.tag} {attrs}>")
        if el.text and el.text.strip():
            parts.append(re.sub(r"\s+", " ", el.text.strip()))
        for ch in el:
            walk(ch)
            if ch.tail and ch.tail.strip():
                parts.append(re.sub(r"\s+", " ", ch.tail.strip()))
        parts.append(f"</{el.tag}>")

    walk(root)
    return "".join(parts)


def combine(table_hashes: dict[str, str], dom_hash: str) -> str:
    return sha({"tables": table_hashes, "dom": dom_hash})


def compute_state(table_hashes: dict[str, str], dom_html: str) -> dict:
    dom_hash = sha(normalize_dom(dom_html))
    return {"table_hashes": table_hashes, "dom_hash": dom_hash, "initial_state_hash": combine(table_hashes, dom_hash)}
