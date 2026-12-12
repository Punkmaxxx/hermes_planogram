# ruff: noqa
"""Pull a Venice chat out of local browser storage into JSON or Markdown.

Offline and read-only. LevelDB blocks are scraped as text rather than decoded, so
compressed records can be missed; the SQLite source is read properly.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

ORIGIN = "venice"
ROLES = {"user", "assistant", "system"}
HOME = Path.home()

FIREFOX_GLOBS = [
    HOME / ".mozilla/firefox",
    HOME / "snap/firefox/common/.mozilla/firefox",
    HOME / ".var/app/org.mozilla.firefox/.mozilla/firefox",
]
CHROMIUM_GLOBS = [
    HOME / ".config/google-chrome",
    HOME / ".config/chromium",
    HOME / ".config/BraveSoftware/Brave-Browser",
    HOME / ".config/microsoft-edge",
]


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for x in content:
            if isinstance(x, str):
                parts.append(x)
            elif isinstance(x, dict):
                parts.append(str(x.get("text") or x.get("content") or ""))
        return "\n".join(p for p in parts if p)
    if isinstance(content, dict):
        return str(content.get("text") or content.get("content") or "")
    return ""


def harvest(node, out: list[tuple[str, str, str]], seen: set[str]) -> None:
    if isinstance(node, list):
        for x in node:
            harvest(x, out, seen)
        return
    if not isinstance(node, dict):
        return
    role = node.get("role") or (node.get("author") or {}).get("role") or node.get("sender")
    if isinstance(role, str) and role in ROLES:
        body = text_of(node.get("content") or node.get("parts")
                       or node.get("message") or node.get("text"))
        key = f"{role}\0{body}"
        if body and key not in seen:
            seen.add(key)
            stamp = node.get("created_at") or node.get("createdAt") or node.get("timestamp") or ""
            out.append((str(stamp), role, body))
    for v in node.values():
        harvest(v, out, seen)


def json_blobs(raw: str):
    """Yield balanced {...} substrings, string-aware, so nested JSON parses."""
    i = 0
    while True:
        i = raw.find("{", i)
        if i < 0:
            return
        depth = 0
        in_str = esc = False
        for j in range(i, len(raw)):
            ch = raw[j]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    yield raw[i:j + 1]
                    break
        i += 1


def sqlite_values(db_path: Path) -> list[str]:
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    except sqlite3.Error:
        return []
    vals: list[str] = []
    try:
        tables = [r[0] for r in con.execute(
            "select name from sqlite_master where type='table'")]
        for t in tables:
            try:
                cols = [r[1] for r in con.execute(f"pragma table_info({t})")]
                vcol = next((c for c in ("value", "data") if c in cols), None)
                if not vcol:
                    continue
                for (row,) in con.execute(f"select {vcol} from {t}"):
                    if isinstance(row, bytes):
                        row = row.decode("utf-8", "replace")
                    if row and ORIGIN in row.lower():
                        vals.append(row)
            except sqlite3.Error:
                continue
    finally:
        con.close()
    return vals


def candidates() -> list[Path]:
    files: list[Path] = []
    for root in FIREFOX_GLOBS:
        for prof in root.glob("*"):
            if not prof.is_dir():
                continue
            db = prof / "webappsstore.sqlite"
            if db.is_file():
                files.append(db)
            files += list(prof.glob(f"storage/default/*{ORIGIN}*/**/*.sqlite"))
            files += [p for p in prof.glob(f"storage/default/*{ORIGIN}*/**/*")
                      if p.is_file() and p.suffix in {".ldb", ".log"}]
            files += [p for p in prof.glob(f"storage/default/*{ORIGIN}*/**/*")
                      if p.is_file() and not p.suffix]
    for root in CHROMIUM_GLOBS:
        for prof in root.glob("*"):
            if not prof.is_dir():
                continue
            for sub in ("Local Storage/leveldb", "IndexedDB", "Session Storage"):
                for p in (prof / sub).rglob("*"):
                    if p.is_file() and ORIGIN in str(p).lower() or (
                            p.is_file() and p.parent.name == "leveldb"):
                        files.append(p)
    return sorted(set(files))


def extract(files: list[Path]):
    out: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for path in files:
        chunks: list[str] = []
        if path.suffix == ".sqlite":
            chunks += sqlite_values(path)
        try:
            chunks.append(path.read_bytes().decode("latin-1"))
        except OSError:
            continue
        for chunk in chunks:
            for blob in json_blobs(chunk):
                try:
                    harvest(json.loads(blob), out, seen)
                except (json.JSONDecodeError, RecursionError):
                    continue
    out.sort(key=lambda r: r[0])
    return [(role, body) for _, role, body in out]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", default="chat-export")
    ap.add_argument("--md", action="store_true", help="write Markdown instead of JSON")
    ap.add_argument("--dir", action="append", help="extra directory to scan")
    a = ap.parse_args()

    files = candidates()
    if a.dir:
        for d in a.dir:
            files += [p for p in Path(d).rglob("*") if p.is_file()]
    files = sorted(set(files))
    print(f"scanning {len(files)} storage files")

    msgs = extract(files)
    print(f"extracted {len(msgs)} messages")
    if not msgs:
        print("nothing found — close the browser, or pass --dir with a copied profile",
              file=sys.stderr)
        return

    out = Path(a.out).with_suffix(".md" if a.md else ".json")
    if a.md:
        out.write_text("\n\n".join(f"## {r}\n\n{b}" for r, b in msgs))
    else:
        out.write_text(json.dumps([{"role": r, "content": b} for r, b in msgs], indent=1))
    print(f"wrote {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
