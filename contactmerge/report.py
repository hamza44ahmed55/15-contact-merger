"""Say what the merge did, in a shape a person and a program can both use."""

from __future__ import annotations

import json

from .merge import Plan


def summary(plan: Plan, sources: list[str], skipped: int) -> str:
    """A short account: how many rows came in, how many people came out."""
    people = len(plan.merged)
    rows = sum(len(person.members) for person in plan.merged)
    lines = [
        f"{rows} contacts from {len(sources)} file(s) became {people} people.",
        f"  {rows - people} duplicate row(s) merged away",
        f"  {len(plan.pairs)} pair(s) look like the same person but share no phone or email",
        f"  {len(plan.conflicts)} disagreement(s) inside a merged person",
    ]
    if plan.applied_same or plan.applied_different:
        lines.append(f"  decisions applied: {plan.applied_same} same, {plan.applied_different} different")
    if skipped:
        lines.append(f"  {skipped} row(s) skipped and named in the report")
    return "\n".join(lines)


def details(plan: Plan) -> list[str]:
    """The part the person has to act on: the undecided pairs and the conflicts."""
    lines = []
    if plan.pairs:
        lines.append("")
        lines.append("Same name, no shared phone or email (not merged):")
        for pair in plan.pairs:
            a, b = pair.a, pair.b
            lines.append(
                f"  {a.name or '(no name)'} [{a.source} line {a.row}] "
                f"vs {b.name or '(no name)'} [{b.source} line {b.row}]"
            )
            lines.append(f"    {a.cid}  /  {b.cid}")
    if plan.conflicts:
        lines.append("")
        lines.append("Disagreements inside one person:")
        for conflict in plan.conflicts:
            lines.append(f"  {conflict.kind}: {conflict.detail}")
            lines.append(f"    {', '.join(conflict.members)}")
    return lines


def as_json(plan: Plan, sources: list[str], skipped_rows: list[dict]) -> dict:
    return {
        "sources": sources,
        "people": len(plan.merged),
        "rows_merged": sum(len(person.members) for person in plan.merged),
        "skipped": skipped_rows,
        "people_detail": [
            {
                "name": person.name,
                "phones": person.phones,
                "emails": person.emails,
                "org": person.org,
                "note": person.note,
                "members": person.members,
                "sources": person.sources,
                "rows": person.rows,
            }
            for person in plan.merged
        ],
        "possible_duplicates": [
            {"a": pair.a.cid, "b": pair.b.cid, "reason": pair.reason} for pair in plan.pairs
        ],
        "conflicts": [
            {"kind": conflict.kind, "detail": conflict.detail, "members": conflict.members}
            for conflict in plan.conflicts
        ],
        "decisions_applied": {"same": plan.applied_same, "different": plan.applied_different},
    }


def decisions_template(plan: Plan) -> dict:
    """A file the person fills in: the pairs to confirm or reject, and nothing else."""
    return {
        "same": [],
        "different": [],
        "to_decide": [
            {
                "a": pair.a.cid,
                "b": pair.b.cid,
                "a_name": pair.a.name,
                "b_name": pair.b.name,
                "a_phone": pair.a.phones[0] if pair.a.phones else "",
                "b_phone": pair.b.phones[0] if pair.b.phones else "",
                "reason": pair.reason,
            }
            for pair in plan.pairs
        ],
    }


def dumps(payload) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)
