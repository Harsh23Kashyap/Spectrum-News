import unittest

from helper_functions import renumber_references


class ReferenceRenumbering(unittest.TestCase):
    def test_answer_starting_at_two_is_renumbered(self):
        # Seen on production: references [2] and [3], no [1]. The page links
        # citations by position, so [2] opened the wrong article and [3] nothing.
        answer = (
            "Israel ordered a lockdown [2][3].\n\n"
            "Key facts:\n- Two soldiers were killed [2].\n- Netanyahu announced searches [3].\n\n"
            "References:\n"
            '[2] "Israel orders full lockdown of West Bank", NBC 6 South Florida, October 23, 2026\n'
            '[3] "Israel orders full lockdown of occupied West Bank", NBC News, October 23, 2026'
        )
        out = renumber_references(answer)
        self.assertIn("Israel ordered a lockdown [1][2].", out)
        self.assertIn("- Two soldiers were killed [1].", out)
        self.assertIn("- Netanyahu announced searches [2].", out)
        self.assertIn('[1] "Israel orders full lockdown of West Bank", NBC 6', out)
        self.assertIn('[2] "Israel orders full lockdown of occupied West Bank", NBC News', out)
        self.assertNotIn("[3]", out)

    def test_correct_numbering_is_unchanged(self):
        answer = 'Fact [1]. Other [2].\n\nReferences:\n[1] "A", X, 2026\n[2] "B", Y, 2026'
        self.assertEqual(renumber_references(answer), answer)

    def test_no_reference_block_is_unchanged(self):
        answer = "No relevant articles were found [1]."
        self.assertEqual(renumber_references(answer), answer)

    def test_out_of_order_list_follows_list_order(self):
        answer = 'A [3]. B [1].\n\nReferences:\n[3] "C", X, 2026\n[1] "A", Y, 2026'
        out = renumber_references(answer)
        self.assertIn("A [1]. B [2].", out)
        self.assertIn('[1] "C", X', out)
        self.assertIn('[2] "A", Y', out)


if __name__ == "__main__":
    unittest.main()
