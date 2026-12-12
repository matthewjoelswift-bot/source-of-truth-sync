"""Source-of-truth sync: plan, review, apply, log.

A small public version of the pattern behind a daily sync I run between a
student information system (the source of truth) and a staff tracking board.
All data in this repository is synthetic.

The rules:
  1. One system wins. The source of truth is never written to.
  2. Every field is either MUST_MATCH (corrected) or MAY_DIFFER (left alone).
  3. Nothing changes without a plan you can read first (dry run by default).
  4. Every applied change is logged with its old value, new value and reason.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

DATA = Path(__file__).resolve().parent / "data"

MUST_MATCH = ("status", "program", "start_term", "visa_record_no")
MAY_DIFFER = ("notes", "owner", "last_contacted")


@dataclass(frozen=True)
class Change:
    record_id: str
    action: str          # "update" or "add"
    field: str | None
    old: object
    new: object
    reason: str


def normalize(value):
    """Treat '', None and whitespace as the same 'missing' value."""
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def plan(source: dict[str, dict], tracker: dict[str, dict]) -> list[Change]:
    """Compare the two systems and return the changes the tracker needs.

    Records in the source but not in the tracker are added. Records in the
    tracker but not in the source are NOT deleted: they are reported, because
    deleting is the one mistake you cannot easily undo.
    """
    changes: list[Change] = []
    for rid in sorted(source):
        src = source[rid]
        if rid not in tracker:
            row = {f: src.get(f) for f in MUST_MATCH}
            changes.append(Change(rid, "add", None, None, row, "missing from tracker"))
            continue
        trk = tracker[rid]
        for field in MUST_MATCH:
            want, have = normalize(src.get(field)), normalize(trk.get(field))
            if want != have:
                reason = "filled missing value" if have is None else "did not match source"
                # log the raw old value exactly as it was, so the change log is a true record
                changes.append(Change(rid, "update", field, trk.get(field), want, reason))
    return changes


def orphans(source: dict, tracker: dict) -> list[str]:
    """Tracker rows with no source record: flagged for a person to review."""
    return sorted(set(tracker) - set(source))


def apply(tracker: dict[str, dict], changes: list[Change]) -> dict[str, dict]:
    """Return a new tracker with the planned changes applied."""
    out = {rid: dict(row) for rid, row in tracker.items()}
    for c in changes:
        if c.action == "add":
            out[c.record_id] = dict(c.new)
        elif c.action == "update":
            out[c.record_id][c.field] = c.new
    return out


def audit(source: dict, tracker: dict) -> dict:
    """Summary numbers for an audit report."""
    changes = plan(source, tracker)
    return {
        "rows_checked": len(source),
        "missing_from_tracker": sum(c.action == "add" for c in changes),
        "field_repairs": sum(c.action == "update" for c in changes),
        "orphans_for_review": len(orphans(source, tracker)),
    }


def load(path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv: list[str]) -> int:
    source, tracker = load(DATA / "source.json"), load(DATA / "tracker.json")
    changes = plan(source, tracker)
    print(json.dumps(audit(source, tracker), indent=2))
    for c in changes:
        print(f"  {c.action:6} {c.record_id} {c.field or '':15} {c.old!r} -> {c.new!r}  ({c.reason})")
    if "--apply" not in argv:
        print("\nDry run. Nothing was changed. Re-run with --apply to write the synced tracker.")
        return 0
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(DATA / "change_log.jsonl", "a", encoding="utf-8") as log:
        for c in changes:
            log.write(json.dumps({"at": stamp, **asdict(c)}) + "\n")
    # Write a new file so the sample data (and the test suite) stay unchanged.
    with open(DATA / "tracker.synced.json", "w", encoding="utf-8") as fh:
        json.dump(apply(tracker, changes), fh, indent=2)
    print(f"\nApplied {len(changes)} changes to data/tracker.synced.json and logged them to data/change_log.jsonl.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
