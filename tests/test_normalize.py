import unittest

from contactmerge.normalize import display_phone, email_key, fold_name, name_key, name_tokens, phone_key


class NameTest(unittest.TestCase):
    def test_alef_forms_are_one_name(self):
        self.assertEqual(name_key("أحمد"), name_key("احمد"))
        self.assertEqual(name_key("إبراهيم"), name_key("ابراهيم"))

    def test_teh_marbuta_and_alef_maqsura(self):
        self.assertEqual(name_key("فاطمة"), name_key("فاطمه"))
        self.assertEqual(name_key("مصطفى"), name_key("مصطفي"))

    def test_short_vowels_and_tatweel_are_dropped(self):
        self.assertEqual(name_key("مُحَمَّد"), name_key("محمد"))
        self.assertEqual(name_key("محـــمد"), name_key("محمد"))

    def test_a_space_inside_a_name_does_not_make_a_new_person(self):
        self.assertEqual(name_key("عبد الله"), name_key("عبدالله"))

    def test_punctuation_is_not_part_of_a_name(self):
        self.assertEqual(name_key("Ahmed  Ali."), name_key("ahmed ali"))

    def test_fold_name_keeps_the_words_apart(self):
        self.assertEqual(fold_name("Ahmed  Ali"), "ahmed ali")

    def test_tokens_ignore_order(self):
        self.assertEqual(name_tokens("Ali Ahmed"), name_tokens("ahmed ali"))

    def test_an_empty_name_has_no_key(self):
        self.assertEqual(name_key(""), "")
        self.assertEqual(name_key("   "), "")


class PhoneTest(unittest.TestCase):
    def test_national_and_international_are_one_number(self):
        self.assertEqual(phone_key("0100 123 4567"), phone_key("+20 100 123 4567"))

    def test_double_zero_is_a_country_code(self):
        self.assertEqual(phone_key("00201001234567"), phone_key("+201001234567"))

    def test_arabic_digits_are_numbers(self):
        self.assertEqual(phone_key("٠١٠٠١٢٣٤٥٦٧"), phone_key("01001234567"))

    def test_dashes_and_brackets_are_ignored(self):
        self.assertEqual(phone_key("(0100) 123-4567"), phone_key("01001234567"))

    def test_the_same_last_digits_in_another_country_are_not_the_same_person(self):
        self.assertNotEqual(phone_key("+20 100 123 4567"), phone_key("+1 100 123 4567"))

    def test_two_different_numbers_are_different(self):
        self.assertNotEqual(phone_key("01001234567"), phone_key("01112223344"))

    def test_rubbish_is_not_a_number(self):
        self.assertIsNone(phone_key(""))
        self.assertIsNone(phone_key("call me"))
        self.assertIsNone(phone_key("123"))

    def test_a_very_long_number_is_refused(self):
        self.assertIsNone(phone_key("+20" + "1" * 20))

    def test_display_phone_drops_the_plus(self):
        self.assertEqual(display_phone("+20 100 123 4567"), "201001234567")
        self.assertEqual(display_phone("0020 100 123 4567"), "201001234567")


class EmailTest(unittest.TestCase):
    def test_email_is_lowercased(self):
        self.assertEqual(email_key("Ahmed@Example.COM"), "ahmed@example.com")

    def test_bad_addresses_are_refused(self):
        for value in ["", "ahmed", "a@b", "a@@b.com", "a b@c.com", "a@.com", "a@b."]:
            self.assertIsNone(email_key(value), value)

    def test_a_real_address_passes(self):
        self.assertEqual(email_key(" mona.hassan@mail.example "), "mona.hassan@mail.example")


if __name__ == "__main__":
    unittest.main()
