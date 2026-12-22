import unittest

from contactmerge.csvio import Contact
from contactmerge.merge import UnionFind, plan


def contact(cid, name="", phones=(), emails=(), org="", note="", source="a.csv", row=2):
    return Contact(cid=cid, name=name, phones=list(phones), emails=list(emails), org=org,
                   note=note, source=source, row=row)


class UnionFindTest(unittest.TestCase):
    def test_two_rows_become_one_group(self):
        uf = UnionFind(["a", "b"])
        self.assertTrue(uf.union("a", "b"))
        self.assertFalse(uf.union("b", "a"))
        self.assertEqual(len(uf.groups()), 1)

    def test_a_chain_collapses_to_one_root(self):
        uf = UnionFind(["a", "b", "c"])
        uf.union("a", "b")
        uf.union("b", "c")
        self.assertEqual(uf.find("a"), uf.find("c"))


class MergeTest(unittest.TestCase):
    def test_a_shared_phone_is_one_person(self):
        result = plan([
            contact("a:2", "Ahmed", phones=["01001234567"], source="old.csv"),
            contact("b:2", "احمد", phones=["+20 100 123 4567"], source="new.csv"),
        ])
        self.assertEqual(len(result.merged), 1)
        self.assertEqual(result.merged[0].members, ["a:2", "b:2"])
        self.assertEqual(len(result.merged[0].phones), 1)

    def test_a_shared_email_is_one_person(self):
        result = plan([
            contact("a:2", "Mona", emails=["mona@example.com"]),
            contact("b:5", "Mona H", emails=["Mona@Example.com"]),
        ])
        self.assertEqual(len(result.merged), 1)

    def test_the_same_name_alone_is_not_merged(self):
        result = plan([
            contact("a:2", "Ahmed Ali", phones=["01001234567"]),
            contact("b:2", "Ahmed Ali", phones=["01112223344"]),
        ])
        self.assertEqual(len(result.merged), 2)
        self.assertEqual(len(result.pairs), 1)
        self.assertIn("same name", result.pairs[0].reason)

    def test_a_decision_can_join_two_rows(self):
        rows = [
            contact("a:2", "Ahmed Ali", phones=["01001234567"]),
            contact("b:2", "Ahmed Ali", phones=["01112223344"]),
        ]
        result = plan(rows, {"same": [["a:2", "b:2"]], "different": []})
        self.assertEqual(len(result.merged), 1)
        self.assertEqual(result.applied_same, 1)

    def test_a_decision_can_keep_two_rows_apart_even_with_one_phone(self):
        rows = [
            contact("a:2", "Ahmed", phones=["01001234567"]),
            contact("b:2", "Ahmed", phones=["01001234567"]),
        ]
        result = plan(rows, {"same": [], "different": [["a:2", "b:2"]]})
        self.assertEqual(len(result.merged), 2)
        self.assertEqual(result.applied_different, 1)
        self.assertEqual(result.pairs, [])

    def test_a_merged_person_keeps_every_number(self):
        result = plan([
            contact("a:2", "Ahmed", phones=["01001234567"]),
            contact("b:2", "Ahmed", phones=["01001234567", "01112223344"]),
        ])
        self.assertEqual(sorted(result.merged[0].phones), ["01001234567", "01112223344"])

    def test_the_longest_name_wins(self):
        result = plan([
            contact("a:2", "Ahmed", emails=["a@example.com"]),
            contact("b:2", "Ahmed Ali Hassan", emails=["a@example.com"]),
        ])
        self.assertEqual(result.merged[0].name, "Ahmed Ali Hassan")

    def test_disagreeing_names_are_reported_not_hidden(self):
        result = plan([
            contact("a:2", "Ahmed Ali", emails=["a@example.com"]),
            contact("b:2", "Ahmed Hassan", emails=["a@example.com"]),
        ])
        self.assertEqual(len(result.conflicts), 1)
        self.assertEqual(result.conflicts[0].kind, "name")

    def test_two_spellings_of_one_arabic_name_are_not_a_conflict(self):
        result = plan([
            contact("a:2", "أحمد علي", emails=["a@example.com"]),
            contact("b:2", "احمد علي", emails=["a@example.com"]),
        ])
        self.assertEqual(result.conflicts, [])

    def test_disagreeing_organisations_are_kept_and_reported(self):
        result = plan([
            contact("a:2", "Ahmed", emails=["a@example.com"], org="Acme"),
            contact("b:2", "Ahmed", emails=["a@example.com"], org="Beta"),
        ])
        self.assertEqual(result.merged[0].org, "Acme / Beta")
        self.assertEqual([c.kind for c in result.conflicts], ["org"])

    def test_three_rows_join_through_a_middle_one(self):
        result = plan([
            contact("a:2", "Ahmed", phones=["01001234567"]),
            contact("b:2", "Ahmed", phones=["01001234567", "01112223344"]),
            contact("c:2", "Ahmed", phones=["01112223344"]),
        ])
        self.assertEqual(len(result.merged), 1)
        self.assertEqual(len(result.merged[0].members), 3)

    def test_notes_from_both_lists_survive(self):
        result = plan([
            contact("a:2", "Ahmed", emails=["a@example.com"], note="met at work"),
            contact("b:2", "Ahmed", emails=["a@example.com"], note="prefers phone calls"),
        ])
        self.assertIn("met at work", result.merged[0].note)
        self.assertIn("prefers phone calls", result.merged[0].note)

    def test_a_contact_with_nothing_to_match_stays_alone(self):
        result = plan([contact("a:2", "Ahmed", phones=["01001234567"]), contact("b:9", "", note="no details")])
        self.assertEqual(len(result.merged), 2)

    def test_an_empty_list_is_an_empty_plan(self):
        result = plan([])
        self.assertEqual(result.merged, [])
        self.assertEqual(result.pairs, [])


if __name__ == "__main__":
    unittest.main()
