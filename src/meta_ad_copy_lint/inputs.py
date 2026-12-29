"""Load ads from CSV, JSON, plain text files, directories or stdin."""
from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

from .lint import Ad

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))

PRIMARY_COLUMNS = [
    "primary_text", "primary text", "primarytext", "primary", "body", "text", "message",
    "ad_copy", "ad copy", "copy", "caption",
]
HEADLINE_COLUMNS = ["headline", "title", "ad_headline", "ad headline", "link_title", "link title"]
DESCRIPTION_COLUMNS = [
    "description", "link_description", "link description", "news_feed_link_description",
    "ad_description", "ad description",
]
ID_COLUMNS = ["id", "ad_id", "ad id", "ad_name", "ad name", "name", "variant", "label"]

TEXT_SUFFIXES = {".txt", ".md", ".markdown"}
SUPPORTED_SUFFIXES = TEXT_SUFFIXES | {".csv", ".tsv", ".json"}


class InputError(Exception):
    pass


def _norm(h: str) -> str:
    return " ".join((h or "").strip().lower().replace("-", " ").replace("_", " ").split())


def _find(header: list, candidates: list) -> str | None:
    lower = {}
    for h in header:
        if h is not None and _norm(h) not in lower:
            lower[_norm(h)] = h
    for c in candidates:
        if _norm(c) in lower:
            return lower[_norm(c)]
    return None


def decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def load_csv(text: str, source: str = "<csv>", columns: dict | None = None) -> list:
    columns = columns or {}
    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    header = reader.fieldnames or []
    if not header:
        raise InputError(f"{source}: CSV has no header row")

    def pick(key, candidates):
        wanted = columns.get(key)
        if wanted:
            m = _find(header, [wanted])
            if not m:
                raise InputError(f"{source}: column '{wanted}' not found. Columns: {', '.join(header)}")
            return m
        return _find(header, candidates)

    p_col = pick("primary_text", PRIMARY_COLUMNS)
    h_col = pick("headline", HEADLINE_COLUMNS)
    d_col = pick("description", DESCRIPTION_COLUMNS)
    id_col = pick("id", ID_COLUMNS)
    if not (p_col or h_col or d_col):
        raise InputError(
            f"{source}: no ad text columns found (looked for primary_text, headline, description). "
            f"Columns: {', '.join(header)}. Use --primary-column/--headline-column/--description-column."
        )

    ads = []
    for n, row in enumerate(reader, start=2):
        def val(col):
            return (row.get(col) or "").strip() if col else ""
        primary, headline, desc = val(p_col), val(h_col), val(d_col)
        rid = val(id_col)
        if not (primary or headline or desc or rid):
            continue  # blank line
        ads.append(Ad(id=rid or f"row {n}", primary_text=primary, headline=headline,
                      description=desc, line=n, source=source))
    return ads


def _json_ad(obj, index: int, source: str) -> Ad:
    if isinstance(obj, str):
        return Ad(id=f"ad {index}", primary_text=obj.strip(), source=source)
    if not isinstance(obj, dict):
        raise InputError(f"{source}: item {index} is not an object or string")
    keys = list(obj.keys())

    def val(candidates):
        k = _find(keys, candidates)
        v = obj.get(k) if k else None
        if isinstance(v, list):  # Meta allows several text options; join them with newlines
            v = "\n".join(str(x) for x in v)
        return str(v).strip() if v is not None else ""

    rid = val(ID_COLUMNS)
    return Ad(id=rid or f"ad {index}", primary_text=val(PRIMARY_COLUMNS), headline=val(HEADLINE_COLUMNS),
              description=val(DESCRIPTION_COLUMNS), source=source)


def load_json(text: str, source: str = "<json>") -> list:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise InputError(f"{source}: invalid JSON: {e}") from None
    if isinstance(data, dict):
        for key in ("ads", "items", "data", "creatives"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            data = [data]
    if not isinstance(data, list):
        raise InputError(f"{source}: JSON must be a list of ads or an object with an 'ads' list")
    return [_json_ad(obj, i, source) for i, obj in enumerate(data, start=1)]


def load_text(text: str, source: str = "<text>", name: str | None = None) -> list:
    """Plain text: the whole text is one ad's primary text.

    If the text has lines like 'Headline: ...' it is parsed as labelled fields.
    Blocks separated by a line of '---' become separate ads.
    """
    blocks = []
    current: list = []
    for line in text.splitlines():
        if line.strip() in ("---", "***", "==="):
            blocks.append("\n".join(current))
            current = []
        else:
            current.append(line)
    blocks.append("\n".join(current))
    blocks = [b for b in blocks if b.strip()]
    ads = []
    for i, block in enumerate(blocks, start=1):
        label = name or source
        rid = label if len(blocks) == 1 else f"{label} #{i}"
        ads.append(_parse_block(block, rid, source))
    return ads


_LABELS = {
    "primary_text": PRIMARY_COLUMNS,
    "headline": HEADLINE_COLUMNS,
    "description": DESCRIPTION_COLUMNS,
    "id": ID_COLUMNS,
}


def _parse_block(block: str, rid: str, source: str) -> Ad:
    fields = {"primary_text": [], "headline": [], "description": []}
    found_label = False
    current = None
    ad_id = rid
    for line in block.splitlines():
        head, sep, rest = line.partition(":")
        key = None
        if sep and len(head) < 30:
            for fname, names in _LABELS.items():
                if _norm(head) in {_norm(n) for n in names}:
                    key = fname
                    break
        if key:
            found_label = True
            current = key
            if key == "id":
                ad_id = rest.strip() or rid
            else:
                fields[key].append(rest.strip())
        elif current and current != "id":
            fields[current].append(line)
        else:
            fields["primary_text"].append(line)
    if not found_label:
        return Ad(id=rid, primary_text=block.strip(), source=source)
    return Ad(id=ad_id, primary_text="\n".join(fields["primary_text"]).strip(),
              headline=" ".join(fields["headline"]).strip(),
              description=" ".join(fields["description"]).strip(), source=source)


def _looks_like_json(text: str) -> bool:
    s = text.lstrip()
    return s.startswith("[") or s.startswith("{")


def _looks_like_csv(text: str) -> bool:
    first = text.lstrip().splitlines()[0] if text.strip() else ""
    cols = [_norm(c) for c in next(csv.reader([first]), [])]
    known = {_norm(c) for c in PRIMARY_COLUMNS + HEADLINE_COLUMNS + DESCRIPTION_COLUMNS}
    return len(cols) > 1 and any(c in known for c in cols)


def load_string(text: str, source: str, kind: str | None = None, columns: dict | None = None) -> list:
    if kind == "csv" or (kind is None and _looks_like_csv(text)):
        return load_csv(text, source, columns)
    if kind == "json" or (kind is None and _looks_like_json(text)):
        return load_json(text, source)
    return load_text(text, source)


def load_path(path_str: str, kind: str | None = None, columns: dict | None = None) -> list:
    if path_str == "-":
        data = sys.stdin.buffer.read()
        return load_string(decode(data), "<stdin>", kind, columns)
    path = Path(path_str)
    if not path.exists():
        raise InputError(f"{path_str}: no such file or directory")
    if path.is_dir():
        files = sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES)
        if not files:
            raise InputError(f"{path_str}: no .csv, .tsv, .json, .txt or .md files found")
        out: list = []
        for f in files:
            out.extend(load_path(str(f), kind, columns))
        return out
    text = decode(path.read_bytes())
    suffix = path.suffix.lower()
    if kind:
        ads = load_string(text, str(path), kind, columns)
    elif suffix in (".csv", ".tsv"):
        ads = load_csv(text, str(path), columns)
    elif suffix == ".json":
        ads = load_json(text, str(path))
    else:
        ads = load_text(text, str(path), name=path.name)
    for a in ads:
        a.source = str(path)
    return ads
