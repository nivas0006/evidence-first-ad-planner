"""Read-only access to the supplied dataset (CSV briefs, SQLite reports, media)."""
from __future__ import annotations
import csv, os, sqlite3, functools
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASET = Path(os.environ.get("DATASET_DIR", ROOT / "dataset"))

_TABLES = {
    "ads": "ads", "case_scopes": "case_scopes", "delivery_report": "delivery_report",
    "outcome_reports": "outcome_reports", "secondary_reports": "secondary_reports",
    "ad_limits": "ad_limits", "ab_tests": "ab_tests",
    "video_segment_metrics": "video_segment_metrics",
}


@functools.lru_cache(maxsize=None)
def table(name: str) -> list[dict]:
    con = sqlite3.connect(DATASET / f"{name}.sqlite")
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(f"select * from {_TABLES[name]}")]
    con.close()
    return rows


@functools.lru_cache(maxsize=None)
def index(name: str, key: str) -> dict:
    out: dict = {}
    for r in table(name):
        out.setdefault(r[key], []).append(r)
    return out


def load_requests(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@functools.lru_cache(maxsize=None)
def brief_text(campaign_id: str) -> str:
    """Campaign briefs are markdown files; find the one that names this campaign_id."""
    for p in sorted((DATASET / "campaign_briefs").glob("*.md")):
        t = p.read_text(encoding="utf-8")
        if campaign_id in t:
            return t
    return ""


def media_path(rel: str) -> Path | None:
    if not rel:
        return None
    p = DATASET / rel
    return p if p.exists() else None
