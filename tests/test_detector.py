import unittest

from detector import (
    LSHIndex,
    analyze,
    kmp_search,
    minhash_signature,
    normalize,
    rabin_karp_windows,
    winnow_fingerprints,
)


class StringMatchingTests(unittest.TestCase):
    def test_normalize_folds_unicode_and_punctuation(self) -> None:
        self.assertEqual(normalize("  Ｈello,   WORLD! café "), "hello world café")

    def test_kmp_finds_overlapping_matches_and_empty_pattern(self) -> None:
        self.assertEqual(kmp_search("ababa", "aba"), [0, 2])
        self.assertEqual(kmp_search("anything", ""), [])

    def test_rabin_karp_verifies_windows(self) -> None:
        self.assertEqual(
            rabin_karp_windows("abcde abcde", "xxabcdeyy", window=5),
            [(0, 2), (6, 2)],
        )
        self.assertEqual(rabin_karp_windows("short", "also short", window=6), [])

    def test_winnowing_is_empty_below_shingle_size(self) -> None:
        self.assertEqual(winnow_fingerprints("one two three"), set())
        self.assertEqual(
            winnow_fingerprints("one two three four five six seven eight nine"),
            winnow_fingerprints("one two three four five six seven eight nine"),
        )

    def test_lsh_returns_documents_with_identical_signatures(self) -> None:
        signature = minhash_signature({"one two three four five"})
        index = LSHIndex()
        index.add("reference", signature)
        self.assertEqual(index.query(signature), {"reference"})

    def test_analysis_ranks_copied_source_and_reports_evidence(self) -> None:
        reference = (
            "Cities can reduce their climate impact by improving public "
            "transportation and protecting urban green spaces. These measures "
            "lower emissions while making neighborhoods healthier and resilient."
        )
        result = analyze(
            reference,
            {"source": {"title": "Reference", "text": reference}},
        )
        candidate = result["candidates"][0]
        self.assertEqual(result["overall"], 100)
        self.assertEqual(candidate["doc_id"], "source")
        self.assertTrue(candidate["evidence"])

    def test_analysis_rejects_empty_text(self) -> None:
        with self.assertRaisesRegex(ValueError, "Enter some text"):
            analyze("  ", {"source": {"title": "Reference", "text": "words"}})


if __name__ == "__main__":
    unittest.main()
