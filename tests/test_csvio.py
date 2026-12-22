import tempfile
import unittest
from pathlib import Path

from contactmerge.csvio import ContactsError, formula_safe, read_contacts, write_csv


class ReadTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def write(self, name, text, encoding="utf-8"):
        path = Path(self.folder.name) / name
        path.write_text(text, encoding=encoding)
        return path

    def test_reads_columns_in_any_order(self):
        path = self.write("a.csv", "phone,name\n01001234567,Ahmed\n")
        contacts, skipped = read_contacts(path)
        self.assertEqual(contacts[0].name, "Ahmed")
        self.assertEqual(contacts[0].phones, ["01001234567"])
        self.assertEqual(skipped, [])

    def test_arabic_headers_are_understood(self):
        path = self.write("a.csv", "الاسم,هاتف\nأحمد,01001234567\n")
        contacts, _ = read_contacts(path)
        self.assertEqual(contacts[0].name, "أحمد")

    def test_a_row_with_nothing_usable_is_skipped_and_named(self):
        path = self.write("a.csv", "name,phone\nAhmed,01001234567\n,call me\n")
        contacts, skipped = read_contacts(path)
        self.assertEqual(len(contacts), 1)
        self.assertEqual(skipped[0].row, 3)
        self.assertIn("no usable", skipped[0].reason)

    def test_several_numbers_in_one_cell(self):
        path = self.write("a.csv", "name,phone\nAhmed,01001234567; 01112223344\n")
        contacts, _ = read_contacts(path)
        self.assertEqual(len(contacts[0].phones), 2)

    def test_a_file_without_a_usable_column_is_an_error(self):
        path = self.write("a.csv", "colour,size\nred,large\n")
        with self.assertRaises(ContactsError):
            read_contacts(path)

    def test_an_empty_file_is_an_error(self):
        path = self.write("empty.csv", "")
        with self.assertRaises(ContactsError):
            read_contacts(path)

    def test_bytes_that_are_not_text_are_named(self):
        path = Path(self.folder.name) / "bad.csv"
        path.write_bytes(b"name,phone\n\xff\xfe,01001234567\n")
        with self.assertRaises(ContactsError):
            read_contacts(path)

    def test_a_missing_file_is_named(self):
        with self.assertRaises(ContactsError):
            read_contacts(Path(self.folder.name) / "gone.csv")

    def test_another_encoding_can_be_named(self):
        path = Path(self.folder.name) / "latin.csv"
        path.write_bytes("name,phone\nRené,01001234567\n".encode("latin-1"))
        contacts, _ = read_contacts(path, encoding="latin-1")
        self.assertEqual(contacts[0].name, "René")


class FormulaSafetyTest(unittest.TestCase):
    def test_a_name_that_looks_like_a_formula_is_neutralised(self):
        self.assertEqual(formula_safe("=cmd|calc"), "'=cmd|calc")
        self.assertEqual(formula_safe("+1234"), "'+1234")
        self.assertEqual(formula_safe("-1234"), "'-1234")
        self.assertEqual(formula_safe("@sum"), "'@sum")

    def test_a_leading_space_does_not_hide_a_formula(self):
        self.assertEqual(formula_safe(" =cmd|calc"), "' =cmd|calc")
        self.assertEqual(formula_safe("\t=1+1"), "'\t=1+1")
        self.assertEqual(formula_safe("\u00a0@sum"), "'\u00a0@sum")

    def test_a_normal_name_is_left_alone(self):
        self.assertEqual(formula_safe("Ahmed Ali"), "Ahmed Ali")
        self.assertEqual(formula_safe("أحمد علي"), "أحمد علي")

    def test_a_numeric_column_keeps_a_real_negative_number(self):
        self.assertEqual(formula_safe("-12.5", numeric=True), "-12.5")

    def test_a_numeric_column_that_is_not_a_number_is_still_neutralised(self):
        self.assertEqual(formula_safe("=1+1", numeric=True), "'=1+1")


class WriteTest(unittest.TestCase):
    def test_written_file_neutralises_only_the_dangerous_cell(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "out.csv"
            write_csv(path, ["name", "amount"], [{"name": "=cmd|calc", "amount": "-12.5"}], ("amount",))
            text = path.read_text(encoding="utf-8")
            self.assertIn("'=cmd|calc", text)
            self.assertIn("-12.5", text)
            self.assertNotIn("'-12.5", text)

    def test_a_missing_folder_is_named(self):
        with self.assertRaises(ContactsError):
            write_csv(Path("/nonexistent-folder-xyz/out.csv"), ["name"], [{"name": "a"}])


if __name__ == "__main__":
    unittest.main()
