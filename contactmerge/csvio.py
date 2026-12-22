"""Read a contacts export and write one back without handing a spreadsheet a formula.

Reading is forgiving about column order and column names, and strict about what
it cannot use: a row with no name and no number is skipped and named, rather than
silently dropped. Writing is careful about the one thing a contacts file can do
to the person who opens it: a name that begins with =, +, - or @ becomes a
formula in Excel or Sheets, so those cells are neutralised, while a column the
caller marks as numeric keeps its real numbers, negatives included.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path

from .normalize import display_phone, email_key, phone_key

# A cell that starts with one of these is treated as a formula by a spreadsheet.
RISKY_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

NAME_COLUMNS = ("name", "full name", "display name", "الاسم", "اسم")
PHONE_COLUMNS = ("phone", "mobile", "phone number", "tel", "هاتف", "موبايل", "رقم")
EMAIL_COLUMNS = ("email", "e-mail", "mail", "بريد", "ايميل")
ORG_COLUMNS = ("org", "organization", "company", "جهة", "شركة")
NOTE_COLUMNS = ("note", "notes", "ملاحظات", "ملاحظة")


class ContactsError(Exception):
    """A file that could not be read, named so the message is useful."""


@dataclass
class Contact:
    """One row of one export, before anything is merged."""

    cid: str
    name: str = ""
    phones: list[str] = field(default_factory=list)
    emails: list[str] = field(default_factory=list)
    org: str = ""
    note: str = ""
    source: str = ""
    row: int = 0

    def phone_keys(self) -> set[str]:
        return {k for k in (phone_key(p) for p in self.phones) if k}

    def email_keys(self) -> set[str]:
        return {k for k in (email_key(e) for e in self.emails) if k}


@dataclass
class Skipped:
    source: str
    row: int
    reason: str


def _pick(header: list[str], candidates: tuple[str, ...]) -> int | None:
    lowered = [h.strip().lower() for h in header]
    for want in candidates:
        if want in lowered:
            return lowered.index(want)
    return None


def _split_many(value: str) -> list[str]:
    parts = []
    for piece in value.replace("/", ";").split(";"):
        piece = piece.strip()
        if piece:
            parts.append(piece)
    return parts


def read_contacts(path: Path, encoding: str = "utf-8-sig") -> tuple[list[Contact], list[Skipped]]:
    """Read one CSV export into contacts, and say which rows could not be used."""
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise ContactsError(f"{path}: {error.strerror or error}") from None
    try:
        text = raw.decode(encoding)
    except UnicodeDecodeError as error:
        raise ContactsError(f"{path}: not valid {encoding} near byte {error.start}") from None
    except LookupError:
        raise ContactsError(f"{path}: unknown encoding {encoding!r}") from None

    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration:
        raise ContactsError(f"{path}: the file is empty") from None

    name_at = _pick(header, NAME_COLUMNS)
    phone_at = _pick(header, PHONE_COLUMNS)
    email_at = _pick(header, EMAIL_COLUMNS)
    org_at = _pick(header, ORG_COLUMNS)
    note_at = _pick(header, NOTE_COLUMNS)
    if name_at is None and phone_at is None and email_at is None:
        raise ContactsError(
            f"{path}: no name, phone or email column found (saw: {', '.join(header[:6])})"
        )

    contacts: list[Contact] = []
    skipped: list[Skipped] = []
    for index, row in enumerate(reader, start=2):
        if not any(cell.strip() for cell in row):
            continue
        def cell(at: int | None) -> str:
            if at is None or at >= len(row):
                return ""
            return row[at].strip()

        name = cell(name_at)
        phones = _split_many(cell(phone_at))
        emails = _split_many(cell(email_at))
        usable_phones = [p for p in phones if phone_key(p)]
        usable_emails = [e for e in emails if email_key(e)]
        if not name and not usable_phones and not usable_emails:
            skipped.append(Skipped(str(path), index, "no usable name, phone or email"))
            continue
        contacts.append(
            Contact(
                cid=f"{path.stem}:{index}",
                name=name,
                phones=[display_phone(p) for p in usable_phones],
                emails=usable_emails,
                org=cell(org_at),
                note=cell(note_at),
                source=str(path),
                row=index,
            )
        )
    return contacts, skipped


def formula_safe(value: str, numeric: bool = False) -> str:
    """Make a text cell harmless to a spreadsheet, or keep a real number as it is."""
    if value is None:
        return ""
    text = str(value)
    if numeric:
        try:
            float(text)
        except ValueError:
            return formula_safe(text)
        return text
    # A leading space or other blank is how a cell slips past a check that only
    # looks at the first character: a spreadsheet trims it and then reads "=".
    stripped = text.lstrip(" \t\r\n\u00a0")
    if stripped.startswith(RISKY_PREFIXES):
        return "'" + text
    return text


def write_csv(path: Path, columns: list[str], rows: list[dict], numeric_columns: tuple[str, ...] = ()) -> None:
    """Write the merged list, neutralising any cell a spreadsheet would run."""
    try:
        handle = path.open("w", encoding="utf-8", newline="")
    except OSError as error:
        raise ContactsError(f"{path}: {error.strerror or error}") from None
    with handle:
        writer = csv.writer(handle, quoting=csv.QUOTE_MINIMAL)
        writer.writerow([formula_safe(column) for column in columns])
        for row in rows:
            writer.writerow([formula_safe(row.get(column, ""), column in numeric_columns) for column in columns])
