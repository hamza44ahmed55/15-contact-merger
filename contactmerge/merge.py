"""Merge two contact lists without guessing about people who only look alike.

The work is done with sets. Every phone number and every email address is reduced
to a key, and a set of the keys a contact has is what answers "is this the same
person" in one step: a set finds a value by hashing it and looking in one bucket,
which is why it stays fast when the list has ten thousand rows in it and a list
scan does not. Two contacts that share any key are the same person, so they are
joined. Two contacts that share only a name are *not* joined: a name is not
unique, and merging two different people loses one of them. Those are reported as
possible duplicates and wait for a decision.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .normalize import email_key, name_key, phone_key
from .csvio import Contact


class UnionFind:
    """The smallest structure that can answer "are these two in the same group"."""

    def __init__(self, ids: list[str]) -> None:
        self.parent = {cid: cid for cid in ids}

    def find(self, cid: str) -> str:
        root = cid
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[cid] != root:      # path compression
            self.parent[cid], cid = root, self.parent[cid]
        return root

    def union(self, a: str, b: str) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.parent[rb] = ra
        return True

    def groups(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for cid in self.parent:
            out.setdefault(self.find(cid), []).append(cid)
        return out


@dataclass
class Merged:
    """One person, made of one or more rows."""

    cid: str
    name: str = ""
    phones: list[str] = field(default_factory=list)
    emails: list[str] = field(default_factory=list)
    org: str = ""
    note: str = ""
    members: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    rows: list[int] = field(default_factory=list)


@dataclass
class Pair:
    """Two contacts that look like the same person but share no phone or email."""

    a: Contact
    b: Contact
    reason: str


@dataclass
class Conflict:
    """One person whose two lists disagree about something that is not a key."""

    kind: str
    detail: str
    members: list[str]


@dataclass
class Plan:
    merged: list[Merged]
    pairs: list[Pair]
    conflicts: list[Conflict]
    blocked: list[tuple[str, str]]
    applied_same: int = 0
    applied_different: int = 0


def _blocked_pairs(decisions: dict | None) -> set[frozenset[str]]:
    blocked = set()
    for pair in (decisions or {}).get("different", []):
        if isinstance(pair, list) and len(pair) == 2:
            blocked.add(frozenset((str(pair[0]), str(pair[1]))))
    return blocked


def _forced_pairs(decisions: dict | None) -> list[tuple[str, str]]:
    pairs = []
    for pair in (decisions or {}).get("same", []):
        if isinstance(pair, list) and len(pair) == 2:
            pairs.append((str(pair[0]), str(pair[1])))
    return pairs


def plan(contacts: list[Contact], decisions: dict | None = None) -> Plan:
    """Work out who is the same person, what is left to decide, and what disagrees."""
    by_id = {c.cid: c for c in contacts}
    blocked = _blocked_pairs(decisions)
    uf = UnionFind([c.cid for c in contacts])

    phone_sets: dict[str, set[str]] = {}
    email_sets: dict[str, set[str]] = {}
    for contact in contacts:
        for key in contact.phone_keys():
            phone_sets.setdefault(key, set()).add(contact.cid)
        for key in contact.email_keys():
            email_sets.setdefault(key, set()).add(contact.cid)

    joined = 0
    for bucket in list(phone_sets.values()) + list(email_sets.values()):
        members = sorted(bucket)
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                if frozenset((a, b)) in blocked:
                    continue
                if uf.union(a, b):
                    joined += 1

    forced = 0
    for a, b in _forced_pairs(decisions):
        if a in by_id and b in by_id and frozenset((a, b)) not in blocked:
            if uf.union(a, b):
                forced += 1

    merged: list[Merged] = []
    for _, members in sorted(uf.groups().items()):
        people = [by_id[cid] for cid in sorted(members)]
        merged.append(_merge_group(people))

    # Names that look alike but share no phone or email: a decision, not a merge.
    by_name: dict[str, list[str]] = {}
    for contact in contacts:
        key = name_key(contact.name)
        if key:
            by_name.setdefault(key, []).append(contact.cid)

    pairs: list[Pair] = []
    for key, cids in sorted(by_name.items()):
        roots = {}
        for cid in cids:
            roots.setdefault(uf.find(cid), []).append(cid)
        if len(roots) < 2:
            continue
        representatives = [sorted(group)[0] for group in roots.values()]
        for i in range(len(representatives)):
            for j in range(i + 1, len(representatives)):
                a, b = by_id[representatives[i]], by_id[representatives[j]]
                if frozenset((a.cid, b.cid)) in blocked:
                    continue
                pairs.append(Pair(a=a, b=b, reason="same name, different phone and email"))

    conflicts: list[Conflict] = []
    for person in merged:
        if len(person.members) < 2:
            continue
        names = {name_key(by_id[cid].name) for cid in person.members if by_id[cid].name}
        if len(names) > 1:
            shown = ", ".join(sorted({by_id[cid].name for cid in person.members if by_id[cid].name}))
            conflicts.append(Conflict("name", shown, person.members))
        orgs = {by_id[cid].org.strip().lower() for cid in person.members if by_id[cid].org.strip()}
        if len(orgs) > 1:
            shown = ", ".join(sorted({by_id[cid].org.strip() for cid in person.members if by_id[cid].org.strip()}))
            conflicts.append(Conflict("org", shown, person.members))

    return Plan(
        merged=merged,
        pairs=pairs,
        conflicts=conflicts,
        blocked=[tuple(sorted(p)) for p in blocked],
        applied_same=forced,
        applied_different=len(blocked),
    )


def _merge_group(people: list[Contact]) -> Merged:
    """Put one group of rows together, keeping every phone and every address."""
    names = [p.name for p in people if p.name.strip()]
    name = max(names, key=len) if names else ""
    phones: list[str] = []
    seen_phones: set[str] = set()
    emails: list[str] = []
    seen_emails: set[str] = set()
    orgs: list[str] = []
    notes: list[str] = []
    for person in people:
        for phone in person.phones:
            key = phone_key(phone)
            if key and key not in seen_phones:
                seen_phones.add(key)
                phones.append(phone)
        for email in person.emails:
            key = email_key(email)
            if key and key not in seen_emails:
                seen_emails.add(key)
                emails.append(email)
        if person.org.strip() and person.org.strip() not in orgs:
            orgs.append(person.org.strip())
        if person.note.strip() and person.note.strip() not in notes:
            notes.append(person.note.strip())
    return Merged(
        cid=people[0].cid,
        name=name,
        phones=phones,
        emails=emails,
        org=" / ".join(orgs),
        note=" | ".join(notes),
        members=[p.cid for p in people],
        sources=sorted({p.source.rsplit('/', 1)[-1] for p in people}),
        rows=[p.row for p in people],
    )
