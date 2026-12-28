"""The extended lexicon (data/lexicon) and its fit with the concise glosses, the occurrences and app/v1. No network, no build/ cache needed."""
import hashlib, re, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import lexicon  # noqa: E402
from scripts.concordance import LETTERS, SchemaValidator, letter_path, parse_drafts, read_json  # noqa: E402

LETTER_FILES = {l: read_json(letter_path(l)) for l in LETTERS}
ENTRIES = {lexicon.key_of(e): e for l in LETTERS for e in LETTER_FILES[l]["entries"]}
BLOCKS, PARSE_ERRORS = lexicon.load_lexicon_source()
JSON_DOCS = {f.stem: read_json(f) for f in sorted((ROOT / "data" / "lexicon" / "json").glob("*.json"))}


def occurrence_fingerprint():
    h = hashlib.sha256()
    for k, e in ENTRIES.items():
        h.update((k + ":" + ",".join(f"{o['tokenId']}@{o['verseId']}#{o['tokenPosition']}" for o in e["occurrences"]) + "\n").encode())
    return h.hexdigest()


class Source(unittest.TestCase):
    def test_every_block_is_valid(self):
        index = lexicon.build_index_from(LETTER_FILES)
        errors = PARSE_ERRORS + [e for k, b in BLOCKS.items() for e in lexicon.check_block(k, b, index, bdb=False)]
        self.assertEqual(errors[:10], [])

    def test_every_entry_was_reviewed(self):
        missing = [k for k in ENTRIES if k not in BLOCKS]
        blocked = {line.split("\t")[0] for line in (ROOT / "reviews/lexicon-2/blocked.tsv").read_text(encoding="utf-8").splitlines()
                   if line and not line.startswith("#")} if (ROOT / "reviews/lexicon-2/blocked.tsv").exists() else set()
        self.assertEqual([k for k in missing if k not in blocked][:10], [], "entries with neither a review nor a recorded reason")

    def test_sense_ids_never_disappear(self):
        now = {lexicon.sense_id(k, s["n"]) for k, b in BLOCKS.items() for s in b["senses"]}
        retired = {lexicon.sense_id(k, r["n"]) for k, b in BLOCKS.items() for r in b["retired"]}
        published = set((ROOT / "data/lexicon/sense-ids.txt").read_text(encoding="utf-8").split())
        self.assertEqual(sorted(published - now - retired)[:10], [], "published ids need an X| line when a sense is removed")
        self.assertEqual(sorted(now - published)[:10], [], "run: python3 scripts/lexicon.py build")
        self.assertEqual(sorted(now & retired), [])


class Compiled(unittest.TestCase):
    def test_schema(self):
        v = SchemaValidator()
        for letter, doc in JSON_DOCS.items():
            self.assertEqual(v.errors(doc, v.load("lexicon.schema.json"), "lexicon.schema.json", letter, limit=5), [])

    def test_json_matches_the_text_source(self):
        got = {f"{e['strongNumber']}|{e['lexiconEntryId']}": e for d in JSON_DOCS.values() for e in d["entries"]}
        self.assertEqual(set(got), set(BLOCKS))
        for k, b in BLOCKS.items():
            self.assertEqual([s["id"] for s in got[k]["senses"]], [lexicon.sense_id(k, s["n"]) for s in b["senses"]])
            self.assertEqual(got[k]["concise"], ENTRIES[k]["definitionHe"], k)

    def test_references_between_entries_resolve(self):
        for d in JSON_DOCS.values():
            for e in d["entries"]:
                for r in e["related"]:
                    self.assertIn(f"{r['strongNumber']}|{r['lexiconEntryId']}", ENTRIES)
                for h in e["homographs"]:
                    self.assertIn(h, ENTRIES)

    def test_nothing_is_editorially_approved(self):
        self.assertFalse(any((e.get("definitionVerification") or {}).get("editoriallyApproved") for e in ENTRIES.values()))
        self.assertFalse(any(e["review"]["editoriallyApproved"] for d in JSON_DOCS.values() for e in d["entries"]))


class Regressions(unittest.TestCase):
    """Senses already verified against the sources must never drop out again."""
    def test_required_senses(self):
        failures = []
        for c in read_json(ROOT / "tests/lexicon_regressions.json")["cases"]:
            b, gloss = BLOCKS.get(c["key"]), ENTRIES[c["key"]]["definitionHe"]
            self.assertIsNotNone(b, c["headword"])
            own = {o["verseId"] for o in ENTRIES[c["key"]]["occurrences"]}
            texts = [gloss if s["text"] == "=" else s["text"] for s in b["senses"]] + [f"{p['phrase']} {p['meaning']}" for p in b["phrases"]]
            for r in c["required"]:
                if not any(re.search(r["pattern"], t) for t in texts):
                    failures.append(f"{c['headword']}: no sense for {r['sense']}")
                if r["concise"] and not re.search(r["pattern"], gloss):
                    failures.append(f"{c['headword']}: the concise gloss lost {r['sense']}")
                if not own & set(r["verses"]):
                    failures.append(f"{c['headword']}: {r['verses']} left the entry")
        self.assertEqual(failures, [])


class Compatibility(unittest.TestCase):
    def test_occurrences_and_ids_are_untouched(self):
        expected = (ROOT / "tests/occurrence_fingerprint.txt").read_text().split()[0]
        self.assertEqual(occurrence_fingerprint(), expected)
        self.assertEqual((len(ENTRIES), sum(len(e["occurrences"]) for e in ENTRIES.values())), (9241, 299536))

    def test_drafts_equal_the_letter_files(self):
        """enrich rebuilds definitionHe from data/drafts: if the two differ, a regeneration would undo the review."""
        for letter in LETTERS:
            drafts, errors = parse_drafts(ROOT / "data/drafts" / f"{letter}.txt")
            self.assertEqual(errors, [])
            diff = [lexicon.key_of(e) for e in LETTER_FILES[letter]["entries"] if drafts.get((e["strongNumber"], e["lexiconEntryId"])) != e["definitionHe"]]
            self.assertEqual(diff, [])

    def test_app_v1_keeps_its_contract(self):
        """A future publish-app may change only definitions: the same entries, order, fields and occurrences as the shipped app/v1."""
        shipped = read_json(ROOT / "app/v1/entries.json")
        f = {n: i for i, n in enumerate(shipped["fields"])}
        self.assertEqual(shipped["format"], "bible-concordance-app/1")
        self.assertEqual(shipped["fields"], ["lexiconId", "strong", "letter", "headword", "definitionHe", "definitionStatus", "occurrenceCount", "unplaced"])
        rows = [(r[f["strong"]], r[f["lexiconId"]], r[f["occurrenceCount"]]) for r in shipped["entries"]]
        self.assertEqual(rows, [(e["strongNumber"], e["lexiconEntryId"], len(e["occurrences"])) for e in ENTRIES.values()])
        self.assertTrue(all(0 < len(e["definitionHe"]) <= 220 for e in ENTRIES.values()))


class Format(unittest.TestCase):
    INDEX = {"1|abc": {"verses": ["Gen.1.1", "Gen.2.2"], "qere": [], "stems": {"qal": 2}, "stemVerses": {"qal": ["Gen.1.1"]}, "gloss": "ישן.",
                       "headword": "בָּרָא", "mainPos": "Vq", "letter": "ב", "langs": {"H": 2}, "genders": {}}}

    def errors(self, body, header="@1|abc|edit"):
        blocks, errs = lexicon.parse_blocks(header + "\n" + body)
        return errs + [e for k, b in blocks.items() for e in lexicon.check_block(k, b, self.INDEX, bdb=False)]

    def test_a_good_block(self):
        self.assertEqual(self.errors("G|ליצור יש מאין.\nS|1|qal|c|=|Gen.1.1|OCC\nW|vague|minor|x"), [])

    def test_what_must_be_refused(self):
        good = "G|ליצור יש מאין.\nS|1|qal|c|=|Gen.1.1|OCC\nW|vague|minor|x"
        for wrong, needle in ((good.replace("Gen.1.1", "Gen.9.9"), "not a verse"), (good.replace("qal", "piel"), "not attested"),
                              (good.replace("OCC", "HALOT"), "source"), (good.replace("|c|", "|z|"), "flags"),
                              (good.replace("Gen.1.1", "Gen.2.2"), "has no qal"), (good.split("\nW")[0], "without a W"),
                              (good.replace("יש מאין", "ברא"), "repeats"), (good + "\nX|1|merged", "used twice")):
            self.assertTrue(any(needle in e for e in self.errors(wrong)), (needle, self.errors(wrong)))

    def test_round_trip(self):
        text = "@1|abc|edit\nG|ליצור יש מאין.\nS|1|qal|cf|=|Gen.1.1|OCC S\nX|2|מוזג עם 1\nP|א ב|ג|Gen.1.1\nN|ספק\nR|1|abc|צורה אחרת\nW|vague|minor|x"
        blocks, errs = lexicon.parse_blocks(text)
        self.assertEqual(errs, [])
        self.assertEqual(lexicon.render_block("1|abc", blocks["1|abc"]), text)

    def test_second_review_needs_a_reason(self):
        ok, rep, notes, errs = lexicon.parse_second("OK|1|abc|נבדק\n@2|abd|ok\nS|1|-|c|=|Gen.1.1|OCC")
        self.assertEqual((list(ok), list(rep)), (["1|abc"], []))
        self.assertTrue(errs)


if __name__ == "__main__":
    unittest.main()
