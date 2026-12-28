"""data/senses/*.tsv: which sense an occurrence carries (docs/SENSE_PILOT.md)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import lexicon, senses  # noqa: E402

FILES = sorted((ROOT / "data" / "senses").glob("*.tsv"))
CONFIDENCE = {"high", "medium", "low", "unresolved"}


class SenseAssignments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = lexicon.load_index()
        cls.blocks, _ = lexicon.load_lexicon_source()

    def test_every_file_lists_exactly_the_occurrences_of_its_entry(self):
        self.assertTrue(FILES)
        for f in FILES:
            key = "|".join(f.stem.split("-", 1))
            with self.subTest(key):
                rows = [l.split("\t") for l in f.read_text(encoding="utf-8").splitlines()[1:]]
                self.assertEqual([(r[0], r[1]) for r in rows], [(t, v) for t, v, _, _ in senses.occurrences(key, self.index)])

    def test_sense_ids_exist_and_nothing_is_forced(self):
        for f in FILES:
            key = "|".join(f.stem.split("-", 1))
            valid = {lexicon.sense_id(key, s["n"]) for s in self.blocks[key]["senses"]}
            with self.subTest(key):
                for line in f.read_text(encoding="utf-8").splitlines()[1:]:
                    token, _, ids, confidence, note = line.split("\t")
                    self.assertIn(confidence, CONFIDENCE, token)
                    self.assertLessEqual(set(filter(None, ids.split(","))), valid, token)
                    self.assertEqual(confidence == "unresolved", not ids, token)       # no sense without a level, no level without a sense
                    if not ids: self.assertTrue(note, token)                            # what each reader answered is kept

    def test_files_say_that_no_human_reviewed_them(self):
        for f in FILES:
            self.assertIn("Not human-reviewed", f.read_text(encoding="utf-8").splitlines()[0])


if __name__ == "__main__":
    unittest.main()
