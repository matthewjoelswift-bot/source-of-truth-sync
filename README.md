# source-of-truth-sync

A small, public version of two patterns I use in production at a college, rebuilt here on **synthetic data**. The production systems stay private because they touch student records.

| Production system | What it does | Simplified pattern here |
|---|---|---|
| Champ Data Bot | Daily sync from the student information system (source of truth) to the staff tracking board, about 3,000 records | `sync.py` |
| VisaBot | AI agent that files visa documents to the right student record; had to pass 213 matching tests with zero wrong-student matches before live filing | `matcher.py` |

These are simplified rebuilds of the patterns, not the production code. Production VisaBot uses a language model to read and classify documents; the matching rules here are a plain, explainable scorer that shows the safety logic.

I design these systems and direct AI coding agents (mainly Claude Code) to write the code. Then I review it, audit it against real data and run an evaluation suite after every change. In this repository the suite also runs automatically on every push (GitHub Actions).

## The rules the code enforces

**Sync (`sync.py`)**

1. One system wins. The source of truth is never written to.
2. Every field is either *must match* (corrected) or *may differ* (left alone, such as staff notes).
3. Dry run by default. You read the plan before anything changes.
4. Every applied change is logged with the old value, the new value and the reason.
5. Nothing is deleted automatically. Rows that exist only in the tracker are reported for a person to review.

**Matching (`matcher.py`)**

1. Filing a document to the wrong person is worse than asking a human, so the answer is `MATCH`, `REVIEW` or `NONE`.
2. A match needs a minimum score *and* a clear margin over the runner-up.
3. If a hard identifier (record number, birth date) disagrees with the best candidate, it goes to review, however strong the rest of the evidence looks.
4. Every score comes with the named evidence behind it, so a reviewer can see why.

## Run it

Python 3.10 or newer, no dependencies.

```
python sync.py            # dry run: audit numbers and the planned changes
python sync.py --apply    # write data/tracker.synced.json and append to data/change_log.jsonl
python -m unittest -v     # the evaluation suite
```

Example dry run on the sample data:

```
{
  "rows_checked": 6,
  "missing_from_tracker": 1,
  "field_repairs": 3,
  "orphans_for_review": 1
}
  update S-0418 status          'Applied' -> 'Enrolled'  (did not match source)
  update S-0607 visa_record_no  None -> 'N0000000607'  (filled missing value)
  update S-0714 status          'Enrolled' -> 'Withdrawn'  (did not match source)
  add    S-0822                 None -> {'status': 'Enrolled', 'program': 'Business', 'start_term': 'Spring 2026', 'visa_record_no': 'N0000000822'}  (missing from tracker)

Dry run. Nothing was changed. Re-run with --apply to write the synced tracker.
```

Note what it did not do: `S-0533` has a blank visa number in one system and an empty value in the other, which is the same thing, so it is left alone. `S-9999` exists only in the tracker, so it is reported for a person to review instead of being deleted. Staff notes and owners are never touched.

## What is not here

No real names, records, credentials, endpoints or institution data. Every person and record in this repository is made up.

---
Matthew Swift, Hot Springs, Arkansas. [Portfolio](https://matthewjoelswift-bot.github.io) | [LinkedIn](https://www.linkedin.com/in/matthew-j-swift/)
