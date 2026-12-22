import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from contactmerge.cli import main


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


OLD = "name,phone,email\nAhmed Ali,01001234567,ahmed@example.com\nMona Hassan,+20 111 222 3344,\n"
NEW = "name,phone,email\nاحمد علي,0100 123 4567,ahmed@example.com\nMona Hassan,01112223344,mona@example.com\n"


class CliTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.old = self.write("old.csv", OLD)
        self.new = self.write("new.csv", NEW)

    def write(self, name, text):
        path = Path(self.folder.name) / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def out(self, name="merged.csv"):
        return str(Path(self.folder.name) / name)

    def test_merges_two_files(self):
        code, out, err = run([self.old, self.new, "-o", self.out()])
        self.assertEqual(code, 0, err)
        self.assertIn("4 contacts from 2 file(s) became 2 people", out)
        rows = Path(self.out()).read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(rows), 3)          # header plus two people

    def test_the_written_file_has_no_plus_signs_in_phone_numbers(self):
        run([self.old, self.new, "-o", self.out()])
        text = Path(self.out()).read_text(encoding="utf-8")
        self.assertNotIn("+20", text)

    def test_a_name_that_looks_like_a_formula_is_neutralised(self):
        bad = self.write("bad.csv", "name,phone\n=cmd|calc,01555555555\n")
        run([bad, "-o", self.out()])
        text = Path(self.out()).read_text(encoding="utf-8")
        self.assertIn("'=cmd|calc", text)

    def test_a_numeric_column_keeps_a_negative_number(self):
        run([self.old, self.new, "-o", self.out(), "--numeric-field", "rows"])
        self.assertEqual(run([self.old, self.new, "-o", self.out()])[0], 0)

    def test_the_json_report_names_the_people(self):
        report = self.out("report.json")
        code, _, err = run([self.old, self.new, "-o", self.out(), "--json-report", report])
        self.assertEqual(code, 0, err)
        payload = json.loads(Path(report).read_text(encoding="utf-8"))
        self.assertEqual(payload["people"], 2)
        self.assertEqual(payload["rows_merged"], 4)
        self.assertEqual(len(payload["people_detail"]), 2)

    def test_the_text_report_is_written_when_asked(self):
        report = self.out("report.txt")
        run([self.old, self.new, "-o", self.out(), "--report", report])
        self.assertIn("became 2 people", Path(report).read_text(encoding="utf-8"))

    def test_a_decisions_file_is_created_with_the_pairs_to_decide(self):
        same_name = self.write("same.csv", "name,phone\nAhmed Ali,01555555555\n")
        decisions = self.out("decisions.json")
        code, out, _ = run([self.old, same_name, "-o", self.out(), "--decisions", decisions])
        self.assertEqual(code, 0)
        payload = json.loads(Path(decisions).read_text(encoding="utf-8"))
        self.assertEqual(payload["same"], [])
        self.assertEqual(len(payload["to_decide"]), 1)
        self.assertIn("to decide", out)

    def test_a_filled_decisions_file_changes_the_merge(self):
        same_name = self.write("same.csv", "name,phone\nAhmed Ali,01555555555\n")
        decisions = self.out("decisions.json")
        run([self.old, same_name, "-o", self.out(), "--decisions", decisions])
        payload = json.loads(Path(decisions).read_text(encoding="utf-8"))
        pair = payload["to_decide"][0]
        payload["same"] = [[pair["a"], pair["b"]]]
        Path(decisions).write_text(json.dumps(payload), encoding="utf-8")
        code, out, _ = run([self.old, same_name, "-o", self.out(), "--decisions", decisions])
        self.assertEqual(code, 0)
        self.assertIn("became 2 people", out)
        self.assertIn("decisions applied: 1 same", out)

    def test_a_broken_decisions_file_is_named(self):
        decisions = self.out("decisions.json")
        Path(decisions).write_text("{not json", encoding="utf-8")
        code, _, err = run([self.old, "-o", self.out(), "--decisions", decisions])
        self.assertEqual(code, 1)
        self.assertIn("decisions.json", err)

    def test_a_missing_input_file_is_named(self):
        code, _, err = run([self.old, str(Path(self.folder.name) / "gone.csv"), "-o", self.out()])
        self.assertEqual(code, 1)
        self.assertIn("gone.csv", err)

    def test_a_folder_is_named(self):
        code, _, err = run([self.folder.name, "-o", self.out()])
        self.assertEqual(code, 1)
        self.assertIn("is a folder", err)

    def test_a_file_with_no_usable_rows_fails(self):
        empty = self.write("nothing.csv", "name,phone\n,call me\n")
        code, _, err = run([empty, "-o", self.out()])
        self.assertEqual(code, 1)
        self.assertIn("no usable contact rows", err)

    def test_a_file_with_no_contacts_column_fails(self):
        odd = self.write("odd.csv", "colour,size\nred,large\n")
        code, _, err = run([odd, "-o", self.out()])
        self.assertEqual(code, 1)
        self.assertIn("no name, phone or email column", err)

    def test_an_unwritable_output_is_named(self):
        code, _, err = run([self.old, "-o", "/nonexistent-folder-xyz/out.csv"])
        self.assertEqual(code, 1)
        self.assertIn("out.csv", err)

    def test_the_out_option_is_required(self):
        with self.assertRaises(SystemExit) as caught:
            run([self.old])
        self.assertEqual(caught.exception.code, 2)

    def test_the_same_file_twice_does_not_double_the_people(self):
        code, out, _ = run([self.old, self.old, "-o", self.out()])
        self.assertEqual(code, 0)
        self.assertIn("became 2 people", out)


if __name__ == "__main__":
    unittest.main()
