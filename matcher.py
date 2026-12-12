"""Document-to-person matching with a hard 'no wrong match' rule.

A public, synthetic-data version of the matching step in an agent that files
visa documents to student records. Filing a document to the wrong person is
far worse than asking a human, so the matcher returns one of three answers:

  MATCH   exactly one candidate clears the bar, with a clear margin
  REVIEW  something is close or ambiguous: a person decides
  NONE    nothing plausible

Scoring is deliberately simple and explainable: every point comes from a
named piece of evidence.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import unicodedata

# A record number alone (6 points) is enough to file automatically, because it
# is a unique identifier printed on the document. Anything weaker needs several
# pieces of evidence that add up, and any contradiction sends it to review.
ACCEPT = 6      # minimum score to file automatically
MARGIN = 3      # best candidate must beat the runner-up by this much


def fold(text: str | None) -> str:
    """Lowercase, strip accents and punctuation so 'José' == 'jose'."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = "".join(ch for ch in text.lower() if ch.isalnum() or ch == " ")
    return " ".join(text.split())


@dataclass
class Result:
    decision: str
    record_id: str | None = None
    score: int = 0
    evidence: list[str] = field(default_factory=list)


def score(doc: dict, person: dict) -> tuple[int, list[str]]:
    points, why = 0, []
    if doc.get("record_no") and doc["record_no"] == person.get("record_no"):
        points += 6; why.append("record number matches")
    if fold(doc.get("family_name")) and fold(doc.get("family_name")) == fold(person.get("family_name")):
        points += 2; why.append("family name matches")
    if fold(doc.get("given_name")) and fold(doc.get("given_name")) == fold(person.get("given_name")):
        points += 1; why.append("given name matches")
    if doc.get("birth_date") and doc["birth_date"] == person.get("birth_date"):
        points += 3; why.append("birth date matches")
    if doc.get("sender") and doc["sender"].strip().lower() == (person.get("email") or "").strip().lower():
        points += 1; why.append("sent from the person's email")
    return points, why


HARD_FIELDS = ("record_no", "birth_date")


def contradictions(doc: dict, person: dict) -> list[str]:
    """Hard identifiers on the document that disagree with the person."""
    return [f"{f} disagrees" for f in HARD_FIELDS
            if doc.get(f) and person.get(f) and doc[f] != person[f]]


def match(doc: dict, people: list[dict]) -> Result:
    by_id = {p["id"]: p for p in people}
    scored = sorted(((*score(doc, p), p["id"]) for p in people),
                    key=lambda s: s[0], reverse=True)
    if not scored or scored[0][0] == 0:
        return Result("NONE")
    best_pts, best_why, best_id = scored[0]
    runner_up = scored[1][0] if len(scored) > 1 else 0
    conflicts = contradictions(doc, by_id[best_id])
    if conflicts:
        return Result("REVIEW", best_id, best_pts, best_why + conflicts)
    if best_pts >= ACCEPT and best_pts - runner_up >= MARGIN:
        return Result("MATCH", best_id, best_pts, best_why)
    return Result("REVIEW", best_id, best_pts, best_why)
