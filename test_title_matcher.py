import unittest

from title_matcher import (
    Product,
    match_title,
    normalise,
    parse_price_list,
    similarity,
)

# Sample titles only; not taken from a real supplier email.
SAMPLE_PRICE_LIST = """\
Batman Return to Arkham NS2 - $25.50 5051892198769
FIFA 23 NS - $19.99
The Legend of Zelda Breath of the Wild NS2 $39.00 0045496425759
Mario Kart 8 Deluxe NS $44.50
"""


class NormaliseTests(unittest.TestCase):
    def test_strips_leading_platform_prefixes(self):
        self.assertEqual(normalise("NS2 Mario Kart 8 Deluxe"), "mario kart 8 deluxe")
        self.assertEqual(normalise("NS NS2 FIFA 23"), "fifa 23")

    def test_lowercases_and_drops_punctuation(self):
        self.assertEqual(normalise("Batman: Return to Arkham!"), "batman return to arkham")

    def test_keeps_platform_words_mid_title(self):
        self.assertEqual(normalise("Zelda NS2 Edition"), "zelda ns2 edition")


class SimilarityTests(unittest.TestCase):
    def test_prefix_difference_does_not_lower_score(self):
        self.assertEqual(similarity("NS2 Mario Kart 8 Deluxe", "Mario Kart 8 Deluxe"), 100.0)

    def test_word_order_is_cheap(self):
        self.assertGreaterEqual(similarity("Arkham Batman Return", "Batman Return Arkham"), 85.0)

    def test_unrelated_titles_score_low(self):
        self.assertLess(similarity("FIFA 23 NS", "Mario Kart 8 Deluxe"), 60.0)

    def test_empty_title_scores_zero(self):
        self.assertEqual(similarity("", "FIFA 23"), 0.0)


class ParseTests(unittest.TestCase):
    def test_parses_titles_prices_and_barcodes(self):
        products = parse_price_list(SAMPLE_PRICE_LIST)
        self.assertEqual(len(products), 4)
        self.assertEqual(products[0].title, "Batman Return to Arkham NS2")
        self.assertEqual(products[0].price_usd, 25.50)
        self.assertEqual(products[0].barcode, "5051892198769")
        self.assertEqual(products[3].price_usd, 44.50)
        self.assertIsNone(products[3].barcode)

    def test_skips_lines_without_usd_price(self):
        self.assertEqual(parse_price_list("Hello team, see attached\nno prices here"), [])


class MatchTests(unittest.TestCase):
    def setUp(self):
        self.catalogue = parse_price_list(SAMPLE_PRICE_LIST)

    def test_barcode_match_is_100_percent(self):
        result = match_title("Something else entirely", self.catalogue, buyer_barcode="0045496425759")
        self.assertEqual(result[0].score, 100.0)
        self.assertEqual(result[0].method, "barcode")
        self.assertFalse(result[0].needs_review)

    def test_leading_prefix_variant_matches_with_high_confidence(self):
        # Supplier line is "Mario Kart 8 Deluxe NS"; the trailing NS is not a
        # leading prefix, so the score is high but below 100 and not a barcode.
        result = match_title("NS2 Mario Kart 8 Deluxe", self.catalogue)
        self.assertEqual(result[0].product.title, "Mario Kart 8 Deluxe NS")
        self.assertGreaterEqual(result[0].score, 85.0)
        self.assertFalse(result[0].needs_review)

    def test_exact_title_without_platform_suffix_is_100(self):
        catalogue = [Product("Mario Kart 8 Deluxe", 44.50)]
        result = match_title("NS Mario Kart 8 Deluxe", catalogue)
        self.assertEqual(result[0].score, 100.0)

    def test_candidates_below_60_are_dropped(self):
        result = match_title("Stardew Valley Switch Edition", self.catalogue)
        self.assertTrue(all(c.score >= 60.0 for c in result))

    def test_results_sorted_best_first(self):
        result = match_title("FIFA 23 Standard", self.catalogue)
        scores = [c.score for c in result]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_fuzzy_match_between_60_and_85_is_flagged_for_review(self):
        catalogue = [Product("Batman Return to Arkham", 25.50)]
        result = match_title("Batman Return Arkham Edition Xbox", catalogue)
        self.assertTrue(result)
        self.assertTrue(60.0 <= result[0].score < 85.0)
        self.assertTrue(result[0].needs_review)


if __name__ == "__main__":
    unittest.main()
