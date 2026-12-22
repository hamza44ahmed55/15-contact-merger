/* The page's copy of the merge has to follow the same rules as the Python
   package: same keys, same union, same refusal to merge on a name alone. */

import assert from "node:assert/strict";
import { mergeContacts, toCsv, phoneKey, nameKey, emailKey, displayPhone, formulaSafe } from "../docs/merge.js";

let passed = 0;
function check(name, fn) {
  try {
    fn();
    passed += 1;
  } catch (error) {
    console.error(`FAIL ${name}: ${error.message}`);
    process.exitCode = 1;
  }
}

const row = (id, name, phones = [], emails = [], source = "a.csv", line = 2) => ({ id, name, phones, emails, source, row: line });

check("national and international numbers match", () => {
  assert.equal(phoneKey("0100 123 4567"), phoneKey("+20 100 123 4567"));
});

check("double zero is a country code", () => {
  assert.equal(phoneKey("00201001234567"), phoneKey("+201001234567"));
});

check("arabic digits are numbers", () => {
  assert.equal(phoneKey("٠١٠٠١٢٣٤٥٦٧"), phoneKey("01001234567"));
});

check("the same last digits in another country are not the same person", () => {
  assert.notEqual(phoneKey("+20 100 123 4567"), phoneKey("+1 100 123 4567"));
});

check("rubbish is not a number", () => {
  assert.equal(phoneKey("call me"), null);
  assert.equal(phoneKey("123"), null);
});

check("a plus sign is dropped on the way out", () => {
  assert.equal(displayPhone("+20 100 123 4567"), "201001234567");
});

check("alef forms are one name", () => {
  assert.equal(nameKey("أحمد"), nameKey("احمد"));
});

check("a space inside a name does not make a new person", () => {
  assert.equal(nameKey("عبد الله"), nameKey("عبدالله"));
});

check("short vowels are dropped", () => {
  assert.equal(nameKey("مُحَمَّد"), nameKey("محمد"));
});

check("an email is lowercased", () => {
  assert.equal(emailKey("Ahmed@Example.COM"), "ahmed@example.com");
});

check("a bad email is refused", () => {
  for (const value of ["", "ahmed", "a@b", "a@@b.com"]) assert.equal(emailKey(value), null, value);
});

check("a shared phone is one person", () => {
  const result = mergeContacts([row("a:2", "Ahmed", ["01001234567"]), row("b:2", "احمد", ["+20 100 123 4567"])]);
  assert.equal(result.people.length, 1);
  assert.deepEqual(result.people[0].members, ["a:2", "b:2"]);
});

check("a shared email is one person", () => {
  const result = mergeContacts([row("a:2", "Mona", [], ["mona@example.com"]), row("b:5", "Mona H", [], ["Mona@Example.com"])]);
  assert.equal(result.people.length, 1);
});

check("the same name alone is not merged", () => {
  const result = mergeContacts([row("a:2", "Ahmed Ali", ["01001234567"]), row("b:2", "Ahmed Ali", ["01112223344"])]);
  assert.equal(result.people.length, 2);
  assert.equal(result.pairs.length, 1);
});

check("a decision can join two rows", () => {
  const result = mergeContacts(
    [row("a:2", "Ahmed Ali", ["01001234567"]), row("b:2", "Ahmed Ali", ["01112223344"])],
    { same: [["a:2", "b:2"]] }
  );
  assert.equal(result.people.length, 1);
});

check("a decision can keep two rows apart", () => {
  const result = mergeContacts(
    [row("a:2", "Ahmed", ["01001234567"]), row("b:2", "Ahmed", ["01001234567"])],
    { different: [["a:2", "b:2"]] }
  );
  assert.equal(result.people.length, 2);
  assert.equal(result.pairs.length, 0);
});

check("every number survives the merge", () => {
  const result = mergeContacts([
    row("a:2", "Ahmed", ["01001234567"]),
    row("b:2", "Ahmed", ["01001234567", "01112223344"]),
  ]);
  assert.deepEqual(result.people[0].phones, ["01001234567", "01112223344"]);
});

check("three rows join through the middle one", () => {
  const result = mergeContacts([
    row("a:2", "Ahmed", ["01001234567"]),
    row("b:2", "Ahmed", ["01001234567", "01112223344"]),
    row("c:2", "Ahmed", ["01112223344"]),
  ]);
  assert.equal(result.people.length, 1);
  assert.equal(result.people[0].members.length, 3);
});

check("the longest name wins", () => {
  const result = mergeContacts([
    row("a:2", "Ahmed", [], ["a@example.com"]),
    row("b:2", "Ahmed Ali Hassan", [], ["a@example.com"]),
  ]);
  assert.equal(result.people[0].name, "Ahmed Ali Hassan");
});

check("disagreeing names are reported", () => {
  const result = mergeContacts([
    row("a:2", "Ahmed Ali", [], ["a@example.com"]),
    row("b:2", "Ahmed Hassan", [], ["a@example.com"]),
  ]);
  assert.equal(result.conflicts.length, 1);
  assert.equal(result.conflicts[0].kind, "name");
});

check("two spellings of one arabic name are not a conflict", () => {
  const result = mergeContacts([
    row("a:2", "أحمد علي", [], ["a@example.com"]),
    row("b:2", "احمد علي", [], ["a@example.com"]),
  ]);
  assert.deepEqual(result.conflicts, []);
});

check("a contact with nothing to match stays alone", () => {
  const result = mergeContacts([row("a:2", "Ahmed", ["01001234567"]), row("b:9", "", [])]);
  assert.equal(result.people.length, 2);
});

check("an empty list is an empty result", () => {
  const result = mergeContacts([]);
  assert.deepEqual(result.people, []);
  assert.equal(result.rowsIn, 0);
});

check("a formula-looking name is neutralised on the way out", () => {
  assert.equal(formulaSafe("=SUM(A1)"), "'=SUM(A1)");
  assert.equal(formulaSafe("+1234"), "'+1234");
  assert.equal(formulaSafe("@sum"), "'@sum");
});

check("a leading space does not hide a formula", () => {
  assert.equal(formulaSafe(" =cmd|calc"), "' =cmd|calc");
  assert.equal(formulaSafe("\t=1+1"), "'\t=1+1");
});

check("a normal name is untouched", () => {
  assert.equal(formulaSafe("أحمد علي"), "أحمد علي");
});

check("a numeric value keeps its real number", () => {
  assert.equal(formulaSafe("-12.5", true), "-12.5");
});

check("the exported csv carries the guard", () => {
  const csv = toCsv([{ name: "=cmd|calc", phones: ["01555555555"], emails: [], sources: ["new.csv"] }]);
  assert.ok(csv.includes("'=cmd|calc"));
  assert.ok(!csv.includes(",=cmd"));
});

console.log(`browser engine: ${passed} checks passed`);
if (process.exitCode) console.error("some checks failed");
