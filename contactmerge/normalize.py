"""Turn the same person's details into the same key, whatever the phone wrote.

Two contact lists disagree about spelling before they disagree about anything
else: a phone saved as 0100 123 4567 on one and +20 100 123 4567 on the other is
one line, and a name written أحمد in one export and احمد in the other is one
person. Every value is therefore reduced to a key first, and the key is what the
sets in merge.py hold. Nothing here reads a file: it is all string work, so it is
the part that can be tested without a single fixture.
"""

from __future__ import annotations

import re

# Harakat, tanween, shadda, sukun, the Quranic marks and the tatweel.
_MARKS = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")

_LETTERS = {
    "\u0623": "\u0627",  # أ -> ا
    "\u0625": "\u0627",  # إ -> ا
    "\u0622": "\u0627",  # آ -> ا
    "\u0671": "\u0627",  # ٱ -> ا
    "\u0649": "\u064a",  # ى -> ي
    "\u0626": "\u064a",  # ئ -> ي
    "\u0624": "\u0648",  # ؤ -> و
    "\u0629": "\u0647",  # ة -> ه
}

_DIGITS = str.maketrans(
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
    "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9",
    "01234567890123456789",
)

_TRANSLATE = str.maketrans(_LETTERS)

_NOT_NAME = re.compile(r"[^\w\s]+", re.UNICODE)
_SPACES = re.compile(r"\s+")
_NOT_PHONE = re.compile(r"\D+")

# A number shorter than this has no country code in it at all, so the whole
# number is the key. Anything longer is compared with its country code included:
# comparing only the last few digits would make a number in one country the same
# person as a number in another that happens to end the same way.
SHORT_NUMBER = 10


def fold_name(text: str) -> str:
    """The folded spelling of a name: no marks, folded letters, single spaces."""
    cleaned = _MARKS.sub("", text or "")
    cleaned = cleaned.translate(_TRANSLATE).translate(_DIGITS).lower()
    cleaned = _NOT_NAME.sub(" ", cleaned)
    return _SPACES.sub(" ", cleaned).strip()


def name_key(text: str) -> str:
    """The key a name is matched on: the folded spelling with the spaces removed.

    Removing the spaces is what makes "عبد الله" and "عبدالله" one key. It is a
    guess about Arabic names, and the README says so.
    """
    return fold_name(text).replace(" ", "")


def name_tokens(text: str) -> frozenset[str]:
    """The set of words in a name, for matching a reordered name."""
    return frozenset(fold_name(text).split())


def phone_digits(raw: str) -> str:
    """Every digit in the value, Arabic-Indic digits included."""
    return _NOT_PHONE.sub("", (raw or "").translate(_DIGITS))


def phone_key(raw: str, default_country: str = "20") -> str | None:
    """The key two phone numbers are matched on, or None if it is not a number.

    A leading 00 or + is a country code, a single leading 0 is a national number
    and gets the default country, and the key is the whole number with its country
    code in it, so 0100 123 4567 and +20 100 123 4567 are one key while the same
    last digits in another country are not.
    """
    text = (raw or "").strip()
    digits = phone_digits(text)
    if not digits:
        return None
    country = phone_digits(default_country) or "20"
    if text.startswith("00"):
        digits = digits[2:]
    elif text.startswith("+"):
        pass
    elif digits.startswith("0"):
        digits = country + digits[1:]
    elif len(digits) <= 9:
        digits = country + digits
    if len(digits) < 7 or len(digits) > 15:
        return None
    return digits if len(digits) >= SHORT_NUMBER else digits[-9:]


def email_key(raw: str) -> str | None:
    """The key an email is matched on, or None if it is not an address."""
    text = (raw or "").strip().lower()
    if text.count("@") != 1:
        return None
    local, _, domain = text.partition("@")
    if not local or "." not in domain or domain.startswith(".") or domain.endswith("."):
        return None
    if " " in text:
        return None
    return text


def display_phone(raw: str) -> str:
    """A phone as it should be written back out: digits only, no plus sign.

    A leading + is what a spreadsheet reads as the start of a formula, so the
    merged file keeps the number as digits and the country code stays in it.
    """
    text = (raw or "").strip()
    digits = phone_digits(text)
    if text.startswith("00"):
        digits = digits[2:]
    return digits
