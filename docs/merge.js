/* The merging engine the page runs, written to match contactmerge/ in Python:
   fold a value to a key, put the keys in a set, and let the set answer "is this
   the same person" in one step instead of comparing every row with every other. */

const MARKS = /[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]/g;
const LETTERS = {
  "\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627",
  "\u0649": "\u064a", "\u0626": "\u064a", "\u0624": "\u0648", "\u0629": "\u0647",
};
const DIGITS = {
  "\u0660": "0", "\u0661": "1", "\u0662": "2", "\u0663": "3", "\u0664": "4",
  "\u0665": "5", "\u0666": "6", "\u0667": "7", "\u0668": "8", "\u0669": "9",
  "\u06f0": "0", "\u06f1": "1", "\u06f2": "2", "\u06f3": "3", "\u06f4": "4",
  "\u06f5": "5", "\u06f6": "6", "\u06f7": "7", "\u06f8": "8", "\u06f9": "9",
};

export const SHORT_NUMBER = 10;

export function foldName(text) {
  return String(text || "")
    .replace(MARKS, "")
    .replace(/[\u0623\u0625\u0622\u0671\u0649\u0626\u0624\u0629]/g, (ch) => LETTERS[ch])
    .replace(/[\u0660-\u0669\u06f0-\u06f9]/g, (ch) => DIGITS[ch])
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s]+/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function nameKey(text) {
  return foldName(text).replace(/ /g, "");
}

export function phoneDigits(raw) {
  return String(raw || "").replace(/[\u0660-\u0669\u06f0-\u06f9]/g, (ch) => DIGITS[ch]).replace(/\D+/g, "");
}

export function phoneKey(raw, country = "20") {
  const text = String(raw || "").trim();
  let digits = phoneDigits(text);
  if (!digits) return null;
  if (text.startsWith("00")) digits = digits.slice(2);
  else if (text.startsWith("+")) { /* already international */ }
  else if (digits.startsWith("0")) digits = country + digits.slice(1);
  else if (digits.length <= 9) digits = country + digits;
  if (digits.length < 7 || digits.length > 15) return null;
  return digits.length >= SHORT_NUMBER ? digits : digits.slice(-9);
}

export function emailKey(raw) {
  const text = String(raw || "").trim().toLowerCase();
  if (text.split("@").length !== 2) return null;
  const [local, domain] = text.split("@");
  if (!local || !domain.includes(".") || domain.startsWith(".") || domain.endsWith(".")) return null;
  if (/\s/.test(text)) return null;
  return text;
}

export function displayPhone(raw) {
  const text = String(raw || "").trim();
  let digits = phoneDigits(text);
  if (text.startsWith("00")) digits = digits.slice(2);
  return digits;
}

const RISKY = ["=", "+", "-", "@", "\t", "\r"];

export function formulaSafe(value, numeric = false) {
  const text = String(value ?? "");
  if (numeric) return Number.isFinite(Number(text)) && text.trim() !== "" ? text : formulaSafe(text, false);
  // A leading blank is how a cell slips past a check of the first character:
  // a spreadsheet trims it and then reads the "=".
  const stripped = text.replace(/^[ \t\r\n\u00a0]+/, "");
  return RISKY.some((prefix) => stripped.startsWith(prefix)) ? "'" + text : text;
}

class UnionFind {
  constructor(ids) {
    this.parent = new Map(ids.map((id) => [id, id]));
  }
  find(id) {
    let root = id;
    while (this.parent.get(root) !== root) root = this.parent.get(root);
    let walk = id;
    while (this.parent.get(walk) !== root) {
      const next = this.parent.get(walk);
      this.parent.set(walk, root);
      walk = next;
    }
    return root;
  }
  union(a, b) {
    const ra = this.find(a), rb = this.find(b);
    if (ra === rb) return false;
    this.parent.set(rb, ra);
    return true;
  }
  groups() {
    const out = new Map();
    for (const id of this.parent.keys()) {
      const root = this.find(id);
      if (!out.has(root)) out.set(root, []);
      out.get(root).push(id);
    }
    return out;
  }
}

export function mergeContacts(rows, { same = [], different = [] } = {}) {
  const byId = new Map(rows.map((row) => [row.id, row]));
  const blocked = new Set(different.map((pair) => [...pair].sort().join("|")));
  const uf = new UnionFind(rows.map((row) => row.id));
  const buckets = new Map();

  for (const row of rows) {
    for (const key of row.phones.map((p) => phoneKey(p)).filter(Boolean)) {
      const bucket = "p:" + key;
      if (!buckets.has(bucket)) buckets.set(bucket, new Set());
      buckets.get(bucket).add(row.id);
    }
    for (const key of row.emails.map((e) => emailKey(e)).filter(Boolean)) {
      const bucket = "e:" + key;
      if (!buckets.has(bucket)) buckets.set(bucket, new Set());
      buckets.get(bucket).add(row.id);
    }
  }

  for (const bucket of buckets.values()) {
    const members = [...bucket].sort();
    for (let i = 0; i < members.length; i += 1) {
      for (let j = i + 1; j < members.length; j += 1) {
        if (blocked.has([members[i], members[j]].sort().join("|"))) continue;
        uf.union(members[i], members[j]);
      }
    }
  }
  for (const [a, b] of same) {
    if (byId.has(a) && byId.has(b) && !blocked.has([a, b].sort().join("|"))) uf.union(a, b);
  }

  const people = [];
  for (const members of uf.groups().values()) {
    const ids = [...members].sort();
    const group = ids.map((id) => byId.get(id));
    const phones = [];
    const seenPhones = new Set();
    const emails = [];
    const seenEmails = new Set();
    for (const row of group) {
      for (const phone of row.phones) {
        const key = phoneKey(phone);
        if (key && !seenPhones.has(key)) { seenPhones.add(key); phones.push(displayPhone(phone)); }
      }
      for (const email of row.emails) {
        const key = emailKey(email);
        if (key && !seenEmails.has(key)) { seenEmails.add(key); emails.push(email); }
      }
    }
    const names = group.map((row) => row.name).filter(Boolean);
    people.push({
      id: ids[0],
      name: names.sort((a, b) => b.length - a.length)[0] || "",
      phones,
      emails,
      members: ids,
      sources: [...new Set(group.map((row) => row.source))],
      rows: group.map((row) => row.row),
    });
  }
  people.sort((a, b) => a.id.localeCompare(b.id));

  const byName = new Map();
  for (const row of rows) {
    const key = nameKey(row.name);
    if (!key) continue;
    if (!byName.has(key)) byName.set(key, []);
    byName.get(key).push(row.id);
  }
  const pairs = [];
  for (const ids of byName.values()) {
    const roots = new Map();
    for (const id of ids) {
      const root = uf.find(id);
      if (!roots.has(root)) roots.set(root, []);
      roots.get(root).push(id);
    }
    if (roots.size < 2) continue;
    const reps = [...roots.values()].map((group) => [...group].sort()[0]);
    for (let i = 0; i < reps.length; i += 1) {
      for (let j = i + 1; j < reps.length; j += 1) {
        if (blocked.has([reps[i], reps[j]].sort().join("|"))) continue;
        pairs.push({ a: reps[i], b: reps[j], reason: "same name, different phone and email" });
      }
    }
  }

  const conflicts = [];
  for (const person of people) {
    if (person.members.length < 2) continue;
    const names = new Set(person.members.map((id) => nameKey(byId.get(id).name)).filter(Boolean));
    if (names.size > 1) {
      conflicts.push({ kind: "name", detail: person.members.map((id) => byId.get(id).name).filter(Boolean).join(", ") });
    }
  }

  return { people, pairs, conflicts, rowsIn: rows.length };
}

export function toCsv(people) {
  const head = "name,phones,emails,sources";
  const lines = people.map((person) =>
    [formulaSafe(person.name), formulaSafe(person.phones.join("; ")), formulaSafe(person.emails.join("; ")), formulaSafe(person.sources.join("; "))].join(",")
  );
  return [head, ...lines].join("\n");
}
