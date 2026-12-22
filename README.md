# دمج جهات الاتصال · Contact merger

You change phones, and now you have two contact lists with the same people in
them: one from the old phone, one from the new one, and neither is complete. The
same person is saved three ways. A number written 0100 123 4567 on one phone and
+20 100 123 4567 on the other is one line, and a name written أحمد in one export
and احمد in the other is one person. Merging them by hand is an evening of
scrolling, and merging them with a spreadsheet is how you lose somebody: a name
is not unique, and two people called Ahmed Ali are not one Ahmed Ali.

**The idea:** find the same person with a set, not a scan. Every phone number and
every email becomes a key, the keys of one contact are a set, and asking "have I
seen this person already?" is a hash lookup instead of a comparison with every
other row. That is the same set a mail server keeps for blocked senders, the same
one a phone's dialler uses to find a number, and the same one behind "you already
have this contact" in any address book.

Live page: https://hamza44ahmed55.github.io/15-contact-merger/

## What it does

```bash
python3 merge_contacts.py old.csv new.csv -o merged.csv
python3 merge_contacts.py old.csv new.csv -o merged.csv --decisions decisions.json
python3 merge_contacts.py old.csv new.csv -o merged.csv --json-report report.json
```

The merged file keeps every number and every address from both rows, the notes
from both, and a column saying which file and line each person came from. The
report says how many rows became how many people, which pairs look like the same
person but share no number or address, and where a merged person's two lists
disagree about a name or an organisation.

## What it does with real files

- **A shared number or a shared email merges two rows.** Nothing else does. A
  name on its own is reported as a question, because two people can share one.
- **Numbers are reduced to one form before they are compared.** A leading `+` or
  `00` is a country code, a single leading `0` is a national number, Arabic-Indic
  digits are read as digits, and the key keeps the country code, so two countries
  cannot collide on the last few digits. A number written with no country code at
  all is read as Egyptian (20), which is what the exports this was built for use.
- **Names are folded before they are compared.** The alef forms, alef maqsura,
  teh marbuta, the short vowels and the tatweel are folded, and a space inside a
  name is ignored, so عبد الله and عبدالله are one key. That last rule is a guess
  about Arabic names and it is stated here rather than hidden.
- **Nothing is merged that a person has not agreed to.** The pairs that share a
  name only are written to a decisions file with both ids. Fill it in with `same`
  or `different` and run the same command again: the answer is applied, and the
  report says how many decisions were used.
- **A disagreement is reported, not silently resolved.** If two rows for one
  person spell the name differently, the report names both spellings; if they
  name different organisations, both are kept in the merged row.
- **Errors are named, not swallowed.** A missing file, a folder where a file was
  expected, bytes that are not text, a file with no name, phone or email column,
  a decisions file that is not JSON, an output path that cannot be written: each
  is a message on stderr and exit code 1. Usage mistakes exit 2.
- **The exported CSV cannot become a formula.** A name that begins with `=`, `+`,
  `-` or `@` is written with a leading apostrophe, so Excel and Sheets show it as
  text instead of running it, and a leading space does not hide it because the
  check looks past the blanks a spreadsheet trims. A column marked
  `--numeric-field` keeps a real number, negatives included.

## Your real contacts stay on your device

The tool reads the CSV files you point it at and writes one file back. There is
no network code in this project: nothing is uploaded, nothing is logged, and no
third party is contacted. The two lists on the demo page are invented for it and
are part of the page, not a file you hand over.

## The tests

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
node tests/test_merge_js.js
```

68 Python tests cover the folding (each Arabic form, the space inside a name,
vowels, tatweel, punctuation), the phone numbers (national against
international, `00`, Arabic digits, brackets, rubbish, a number that is too long),
the email addresses, the reading (columns in any order, Arabic headers, a row with
nothing usable, several numbers in one cell, a file with no usable column, an
empty file, bytes that are not text, another encoding), the formula guard (a name
that looks like a formula, a real negative number kept, a numeric column that is
not a number), the merge (a shared number, a shared email, a name alone not
merged, decisions in both directions, every number surviving, three rows joining
through a middle one, the longest name winning, conflicts reported, an empty
list), and the command line (the merged file, the reports, the decisions file
being created and then applied, a broken decisions file, a missing input, a
folder, no usable rows, an unwritable output, the required option).

The browser suite (28 checks) runs the same rules against the page's own copy of
the merge, so the page and the tool cannot drift apart without a test failing.

## License

MIT. See `LICENSE`.
