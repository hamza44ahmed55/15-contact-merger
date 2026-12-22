"""Merge contact exports and drop the duplicates, without guessing about people."""

from .csvio import Contact, ContactsError, read_contacts, write_csv
from .merge import Merged, Plan, plan
from .normalize import email_key, fold_name, name_key, phone_key

__all__ = [
    "Contact",
    "ContactsError",
    "Merged",
    "Plan",
    "email_key",
    "fold_name",
    "name_key",
    "phone_key",
    "plan",
    "read_contacts",
    "write_csv",
]
