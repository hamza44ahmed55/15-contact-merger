"""The command line: read two exports, merge them, write one file and a report.

Nothing is merged without evidence: a shared phone number or a shared email
address joins two rows, and a shared name on its own does not. The undecided
pairs are written to a decisions file that can be filled in and run again, so the
merge gets better with one answer rather than a guess.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .csvio import ContactsError, read_contacts, write_csv
from .merge import plan
from .report import as_json, decisions_template, details, dumps, summary

COLUMNS = ["name", "phones", "emails", "org", "note", "sources", "rows"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="merge_contacts",
        description="Merge contact exports and drop the duplicates, without guessing.",
    )
    parser.add_argument("files", nargs="+", help="CSV exports to merge")
    parser.add_argument("-o", "--out", required=True, help="the merged CSV to write")
    parser.add_argument("--report", help="write the readable report here as well")
    parser.add_argument("--json-report", help="write the same report as JSON here")
    parser.add_argument("--decisions", help="a decisions file to apply, or to create if it is missing")
    parser.add_argument("--encoding", default="utf-8-sig", help="encoding of the input files")
    parser.add_argument("--numeric-field", action="append", default=[], metavar="COLUMN",
                        help="a column that is a real number and must stay one")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    contacts = []
    skipped = []
    sources = []
    for name in args.files:
        path = Path(name)
        if path.is_dir():
            print(f"merge_contacts: {path}: is a folder, not a file", file=sys.stderr)
            return 1
        try:
            found, dropped = read_contacts(path, args.encoding)
        except ContactsError as error:
            print(f"merge_contacts: {error}", file=sys.stderr)
            return 1
        contacts.extend(found)
        skipped.extend(dropped)
        sources.append(str(path))

    if not contacts:
        print("merge_contacts: no usable contact rows in the files given", file=sys.stderr)
        return 1

    decisions = None
    if args.decisions:
        path = Path(args.decisions)
        if path.exists():
            try:
                decisions = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as error:
                print(f"merge_contacts: {path}: {error}", file=sys.stderr)
                return 1
            if not isinstance(decisions, dict):
                print(f"merge_contacts: {path}: a decisions file must be an object", file=sys.stderr)
                return 1

    result = plan(contacts, decisions)

    if args.decisions and decisions is None:
        template = decisions_template(result)
        Path(args.decisions).write_text(dumps(template), encoding="utf-8")
        if result.pairs:
            print(f"merge_contacts: wrote {args.decisions} with {len(result.pairs)} pair(s) to decide, then run again")

    rows = [
        {
            "name": person.name,
            "phones": "; ".join(person.phones),
            "emails": "; ".join(person.emails),
            "org": person.org,
            "note": person.note,
            "sources": "; ".join(person.sources),
            "rows": "; ".join(str(row) for row in person.rows),
        }
        for person in result.merged
    ]
    try:
        write_csv(Path(args.out), COLUMNS, rows, tuple(args.numeric_field))
    except ContactsError as error:
        print(f"merge_contacts: {error}", file=sys.stderr)
        return 1

    text = summary(result, sources, len(skipped)) + "\n" + "\n".join(details(result))
    if skipped:
        text += "\n\nSkipped rows:\n" + "\n".join(
            f"  {item.source} line {item.row}: {item.reason}" for item in skipped
        )
    print(text)
    if args.report:
        Path(args.report).write_text(text + "\n", encoding="utf-8")
    if args.json_report:
        payload = as_json(result, sources, [{"source": s.source, "row": s.row, "reason": s.reason} for s in skipped])
        Path(args.json_report).write_text(dumps(payload), encoding="utf-8")
    return 0
