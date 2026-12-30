"""data/headword-corrections.tsv: every corrected dictionary form is the form the text writes, and nothing else moves."""
import re, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import headwords
from scripts.concordance import LETTERS, headword_corrections, letter_path, read_json

FORM_ONLY = {"2694|efz", "3450|flc", "5505|isp", "6767|kvl", "7824|mpl", "8014|mxi"}   # a phrase, or only a prefixed / construct / pausal form is written

class HeadwordCorrections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [l.split("\t") for l in (ROOT / "data" / "headword-corrections.tsv").read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")]
        cls.entries = {f"{e['strongNumber']}|{e['lexiconEntryId']}": e for l in LETTERS for e in read_json(letter_path(l))["entries"]}

    def test_applied_and_changed(self):
        self.assertEqual(len(self.rows), len(headword_corrections()))
        for key, source, corrected, *_ in self.rows:
            self.assertNotEqual(source, corrected, key)
            self.assertEqual(self.entries[key]["headword"], corrected, key)

    def test_the_text_writes_the_form(self):
        for key, _, corrected, evidence, _ in self.rows:
            form, verse = evidence.split("@")
            parts = {headwords.bare(p) for o in self.entries[key]["occurrences"] if o["verseId"] == verse for p in o["form"].split("/")}
            self.assertIn(form, parts, f"{key}: {verse} does not have {form}")
            if key not in FORM_ONLY:
                self.assertEqual(headwords.skeleton(form), headwords.skeleton(headwords.bare(corrected)), key)

if __name__ == "__main__":
    unittest.main()
