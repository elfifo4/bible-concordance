import json
import tempfile
import unittest
from pathlib import Path

from scripts import concordance as cli
from scripts.concordance import lemma_refs, resolve, generate_all, merge_letter, letter_status
from scripts.import_morphhb import run as import_run

LEXICAL_INDEX = """<?xml version="1.0"?><index xmlns="http://openscriptures.github.com/morphhb/namespace">
<part id="a">
<entry id="jkq"><w xlit="al">עַל</w><xref strong="5921" bdb="j.ab.ac"/></entry>
<entry id="frj"><w xlit="ol">עֹל</w><xref strong="5921" bdb="j.ab.ad"/></entry>
<entry id="del"><w xlit="vav">וָו</w><xref strong="2053" bdb="f.aa.ab"/></entry>
<entry id="zzz"><w xlit="aramaic">מִלָּה</w><xref strong="4406"/></entry>
</part></index>"""
AUG_INDEX = """<?xml version="1.0"?><index xmlns="http://openscriptures.github.com/morphhb/namespace">
<w aug="5921a">jkq</w><w aug="5921b">frj</w><w aug="2053">del</w></index>"""
WLC = """<?xml version="1.0"?><osis xmlns="http://www.bibletechnologies.net/2003/OSIS/namespace">
<osisText><div type="book" osisID="Exod"><chapter osisID="Exod.1">
<verse osisID="Exod.1.1">
<w lemma="5921 a" morph="HR" id="t1">עַל</w>
<note type="variant"><catchWord>x</catchWord><rdg type="x-qere"><w lemma="5921 a" id="q1">עַל</w></rdg></note>
<w lemma="c/2053" morph="HC/Ncmsa" id="t2">וְ/וָו</w>
<w lemma="l" morph="HR" id="t3">לְ</w>
<w lemma="5921 b" morph="HNcmsa" id="t4">עֹל</w>
<w lemma="4406" morph="HNcfsa" id="t5">מִלָּה</w>
</verse></chapter></div></osisText></osis>"""


class LemmaRefsTest(unittest.TestCase):
    def test_suffix_is_kept_as_aug_key(self):
        self.assertEqual(lemma_refs("5921 a"), [("5921", "5921a")])
        self.assertEqual(lemma_refs("c/5921 a"), [("5921", "5921a")])
        self.assertEqual(lemma_refs("c/d/1121"), [("1121", "1121")])
        self.assertEqual(lemma_refs("1961 a/3068"), [("1961", "1961a"), ("3068", "3068")])

    def test_prefix_only_lemmas_have_no_strong(self):
        self.assertEqual(lemma_refs("l"), [])
        self.assertEqual(lemma_refs(""), [])
        self.assertEqual(lemma_refs(None), [])


class ResolveTest(unittest.TestCase):
    entries = {"jkq": "עַל", "frj": "עֹל", "del": "וָו"}
    strong_index = {"5921": {"jkq", "frj"}, "2053": {"del"}}
    aug = {"5921a": "jkq", "5921b": "frj", "2053": "del"}

    def test_homograph_suffix_resolves_through_aug_index(self):
        self.assertEqual(resolve("5921a", "5921", self.entries, self.strong_index, self.aug), ("jkq", "aug-index"))
        self.assertEqual(resolve("5921b", "5921", self.entries, self.strong_index, self.aug), ("frj", "aug-index"))

    def test_bare_number_without_aug_is_ambiguous(self):
        self.assertEqual(resolve("5921", "5921", self.entries, self.strong_index, {}), (None, "ambiguous-strong"))

    def test_unique_strong_fallback(self):
        self.assertEqual(resolve("2053", "2053", self.entries, self.strong_index, {}), ("del", "unique-strong-fallback"))


class GenerateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "wlc").mkdir()
        (root / "wlc" / "Exod.xml").write_text(WLC, encoding="utf-8")
        (root / "lex").mkdir()
        (root / "lex" / "LexicalIndex.xml").write_text(LEXICAL_INDEX, encoding="utf-8")
        (root / "lex" / "AugIndex.xml").write_text(AUG_INDEX, encoding="utf-8")
        self.tokens = root / "tokens.jsonl"
        self.qere = root / "qere.jsonl"
        import_run(root / "wlc", self.tokens, "d" * 40, expected_books=1, qere_output=self.qere)
        self.lex = root / "lex"

    def tearDown(self):
        self.tmp.cleanup()

    def test_written_stream_positions_skip_qere(self):
        positions = {t["tokenId"]: t["tokenPosition"] for t in map(json.loads, self.tokens.read_text().splitlines())}
        # q1 (Qere) takes no position: t2 follows t1 directly.
        self.assertEqual(positions, {"t1": 1, "t2": 2, "t3": 3, "t4": 4, "t5": 5})

    def test_qere_variants_are_stored_under_their_lemma_and_not_counted(self):
        by_letter, _, stats = generate_all(self.tokens, self.lex, self.qere)
        al = next(e for e in by_letter["ע"] if e["lexiconEntryId"] == "jkq")
        self.assertEqual(al["occurrenceCount"], 1)                       # Qere q1 is not an occurrence
        (v,) = al["qereVariants"]
        self.assertEqual((v["verseId"], v["variantOrdinal"], v["matchedWords"]), ("Exod.1.1", 1, [0]))
        self.assertEqual(v["words"][0]["tokenId"], "q1")
        self.assertEqual((v["ketivSpan"], v["ketivAlignment"]), ([], None))
        self.assertEqual(stats["qereVariantsStored"], 1)
        self.assertNotIn("qereVariants", next(e for e in by_letter["ע"] if e["lexiconEntryId"] == "frj"))

    def test_audit_checks_qere_variants_against_the_sidecar(self):
        by_letter, _, _ = generate_all(self.tokens, self.lex, self.qere)
        al = next(e for e in by_letter["ע"] if e["lexiconEntryId"] == "jkq")
        side = {(r["verseId"], r["variantOrdinal"]): r for r in map(json.loads, self.qere.read_text().splitlines())}
        tokens = {t["tokenId"]: t for t in map(json.loads, self.tokens.read_text().splitlines())}
        v = al["qereVariants"][0]
        self.assertEqual(cli.qere_variant_failures(al, v, side, tokens), [])
        bad = dict(v, words=[dict(v["words"][0], form="x")])
        self.assertEqual([f["kind"] for f in cli.qere_variant_failures(al, bad, side, tokens)], ["differs-from-sidecar"])
        other = dict(al, strongNumber="2053")
        self.assertIn("lemma-not-this-entry", [f["kind"] for f in cli.qere_variant_failures(other, v, side, tokens)])
        self.assertEqual([f["kind"] for f in cli.qere_variant_failures(al, dict(v, variantOrdinal=9), side, tokens)],
                         ["not-in-sidecar"])

    def test_homographs_land_in_their_letter_with_distinct_entries(self):
        by_letter, unresolved, stats = generate_all(self.tokens, self.lex)
        ayin = {(e["strongNumber"], e["lexiconEntryId"]): e for e in by_letter["ע"]}
        self.assertEqual(set(ayin), {("5921", "jkq"), ("5921", "frj")})
        self.assertEqual([o["tokenId"] for o in ayin[("5921", "jkq")]["occurrences"]], ["t1"])
        self.assertEqual(by_letter["ו"][0]["occurrences"][0]["tokenPosition"], 2)
        self.assertEqual(stats["tokensWithoutStrong"], 1)       # lemma "l"
        self.assertEqual(stats["headwordWithoutHebrewInitial"], 0)
        self.assertEqual(unresolved, {})                        # 4406 resolves by unique-strong fallback
        self.assertEqual(by_letter["מ"][0]["joinMethod"], "unique-strong-fallback")

    def test_merge_preserves_definitions_and_reports_delta(self):
        by_letter, _, _ = generate_all(self.tokens, self.lex)
        existing = {"letter": "ו", "status": "x", "definitionPilot": {"keep": True}, "entries": [{
            "strongNumber": "2053", "lexiconEntryId": "del", "headword": "וָו", "joinMethod": "aug-index",
            "reviewStatus": "needs-human-review", "occurrenceCount": 1, "definitionHe": "קרס.",
            "definitionVerification": {"editoriallyApproved": False, "strongSourceChecked": True, "bdbSourceChecked": True},
            "occurrences": [{"tokenId": "t2", "verseId": "Exod.1.1", "tokenPosition": 3, "form": "וְ/וָו"}]}]}
        merged, delta = merge_letter("ו", by_letter["ו"], existing)
        self.assertEqual(merged["entries"][0]["definitionHe"], "קרס.")
        self.assertEqual(merged["definitionPilot"], {"keep": True})
        self.assertEqual(merged["entries"][0]["occurrences"][0]["tokenPosition"], 2)
        self.assertEqual(delta["positionChanges"], [{"tokenId": "t2", "verseId": "Exod.1.1", "old": 3, "new": 2}])
        self.assertEqual(delta["entriesAdded"], [])
        self.assertEqual(merged["status"], "source-cross-checked-pending-editorial-review")
        self.assertEqual(list(merged)[-1], "entries")

    def test_status_ladder(self):
        s = {"entries": 2, "withDefinitionHe": 1, "strongSourceChecked": 0, "bdbSourceChecked": 0, "occurrenceCountChecked": 0, "editoriallyApproved": 0}
        self.assertEqual(letter_status(s), "partially-defined-needs-human-review")
        s.update(withDefinitionHe=2)
        self.assertEqual(letter_status(s), "hebrew-glosses-drafted-pending-source-and-editorial-review")
        s.update(editoriallyApproved=2)
        self.assertEqual(letter_status(s), "editorially-approved")


STRONG_XML = ('<?xml version="1.0"?>\r\n<lexicon>\r\n<entry id="H2053">\r\n\t<w pos="n-m" xml:lang="heb">וָו</w>\r\n'
              '\t<source>probably a <def>hook</def>;</source>\r\n\t<meaning>a <def>hook</def></meaning>\r\n'
              '\t<usage>hook.</usage>\r\n</entry>\r\n<entry id="H5921">\r\n\t<w pos="prep">עַל</w>\r\n'
              '\t<meaning><def>above</def></meaning>\r\n\t<usage>above, upon.</usage>\r\n</entry>\r\n</lexicon>\r\n')
BDB_XML = ('<?xml version="1.0"?>\r\n<lexicon>\r\n<entry id="f.aa.ab"><w>וָו</w> <pos>n.m.</pos>\r\n'
           '<def>hook</def>, <def>peg</def>.<status p="255">done</status></entry>\r\n</lexicon>\r\n')


def letter_doc():
    occ = lambda tid, lemma, morph: {"tokenId": tid, "verseId": "Exod.1.1", "tokenPosition": 1, "form": "x",
                                     "readingType": "standard", "lemmaRaw": lemma, "morphRaw": morph, "source": "s"}
    return {"letter": "ו", "status": "x", "summary": {}, "entries": [
        {"strongNumber": "2053", "lexiconEntryId": "del", "headword": "וָו", "occurrenceCount": 2,
         "occurrences": [occ("t2", "c/2053", "HC/Ncmsa"), occ("t9", "2053", "HNcmpa")]},
        {"strongNumber": "5921", "lexiconEntryId": "frj", "headword": "עֹל", "occurrenceCount": 1,
         "occurrences": [occ("t4", "5921 b", "HNcmsa")]}]}


class EnrichLintTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        lex = root / "build" / "sources" / f"hebrewlexicon-{cli.LEXICON_REV}"
        lex.mkdir(parents=True)
        (lex / "LexicalIndex.xml").write_text(LEXICAL_INDEX, encoding="utf-8")
        (lex / "AugIndex.xml").write_text(AUG_INDEX, encoding="utf-8")
        for name, text in (("HebrewStrong.xml", STRONG_XML), ("BrownDriverBriggs.xml", BDB_XML)):
            with (lex / name).open("w", encoding="utf-8", newline="") as fh:
                fh.write(text)
        self.build = root / "build"
        self.letter_file = root / "ו.json"
        self.letter_file.write_text(json.dumps(letter_doc(), ensure_ascii=False), encoding="utf-8")
        self._orig = cli.letter_path
        cli.letter_path = lambda letter: self.letter_file
        self.drafts = root / "drafts.txt"
        self.drafts.write_text("# comment\n2053|del|קרס או יתד לתליית יריעות המשכן.\n5921|frj|מוט עץ על צוואר בהמת משא.\n",
                               encoding="utf-8")

    def tearDown(self):
        cli.letter_path = self._orig
        self.tmp.cleanup()

    def run_cli(self, *argv):
        return cli.main(["--build", str(self.build), *argv])

    def test_morph_pos_uses_the_segment_of_the_strong_number(self):
        o = {"lemmaRaw": "c/2053", "morphRaw": "HC/Ncmsa"}
        self.assertEqual(cli.morph_pos(o, "2053"), "Nc")
        self.assertEqual(cli.morph_pos({"lemmaRaw": "b/5432", "morphRaw": "HR/Vqc"}, "5432"), "Vq")
        self.assertEqual(cli.morph_pos({"lemmaRaw": "5433 b", "morphRaw": "HNpm"}, "5433"), "Npm")
        self.assertEqual(cli.morph_pos({"lemmaRaw": "5922", "morphRaw": "ANcmsa"}, "5922"), "A:Nc")

    def test_worksheet_has_one_line_per_entry(self):
        self.run_cli("worksheet", "--letter", "ו")
        rows = (self.build / "worksheets" / "ו.tsv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(rows), 3)
        cols = rows[1].split("\t")
        self.assertEqual(cols[:5], ["2053", "del", "וָו", "Nc|n-m", "2"])
        self.assertEqual(cols[5], "a hook")
        self.assertEqual(cols[7], "וָו n.m. hook, peg.")
        self.assertEqual(rows[2].split("\t")[7], "")       # frj has no BDB xref

    def test_parse_drafts_reports_malformed_and_duplicates(self):
        self.drafts.write_text("2053|del|א\nbad line\n2053|del|ב\n", encoding="utf-8")
        drafts, errors = cli.parse_drafts(self.drafts)
        self.assertEqual(drafts, {("2053", "del"): "ב"})
        self.assertEqual(len(errors), 2)

    def test_enrich_fills_fields_byte_exact_and_flags_only_found_sources(self):
        before = json.loads(self.letter_file.read_text(encoding="utf-8"))
        self.run_cli("enrich", "--letter", "ו", "--drafts", str(self.drafts))
        d = json.loads(self.letter_file.read_text(encoding="utf-8"))
        vav, ol = d["entries"]
        self.assertEqual([e["occurrences"] for e in d["entries"]], [e["occurrences"] for e in before["entries"]])
        self.assertEqual(vav["definitionHe"], "קרס או יתד לתליית יריעות המשכן.")
        self.assertEqual(vav["definitionReviewStatus"], "source-checked-pending-editorial-review")
        self.assertEqual(vav["definitionOriginalEnglish"]["strong"]["meaningXml"], "a <def>hook</def>")
        self.assertEqual(vav["definitionOriginalEnglish"]["bdb"]["entryBodyXml"],
                         "<w>וָו</w> <pos>n.m.</pos>\r\n<def>hook</def>, <def>peg</def>.")
        v = vav["definitionVerification"]
        self.assertEqual((v["strongSourceChecked"], v["bdbSourceChecked"], v["editoriallyApproved"],
                          v["occurrenceCountChecked"]), (True, True, False, False))   # no audit report yet
        w = ol["definitionVerification"]
        self.assertEqual((w["strongSourceChecked"], w["bdbSourceChecked"]), (True, False))
        self.assertEqual(ol["definitionReviewStatus"], "draft")
        self.assertIn("no mapping was invented", ol["definitionNote"])
        rep = json.loads((self.build / "reports" / "enrich-ו.json").read_text(encoding="utf-8"))
        self.assertEqual(rep["exceptions"][0]["missing"], ["BDB"])

    def test_enrich_marks_occurrences_checked_only_after_a_passing_audit(self):
        (self.build / "reports").mkdir(parents=True)
        (self.build / "reports" / "audit-ו.json").write_text(json.dumps({"pass": True, "checkedOccurrences": 3}))
        self.run_cli("enrich", "--letter", "ו", "--drafts", str(self.drafts))
        d = json.loads(self.letter_file.read_text(encoding="utf-8"))
        self.assertTrue(all(e["definitionVerification"]["occurrenceCountChecked"] for e in d["entries"]))

    def test_enrich_refuses_drafts_for_unknown_entries(self):
        self.drafts.write_text("9999|nope|משהו\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.run_cli("enrich", "--letter", "ו", "--drafts", str(self.drafts))
        self.assertNotIn("definitionHe", json.loads(self.letter_file.read_text(encoding="utf-8"))["entries"][0])

    def test_lint_rules(self):
        e = {"strongNumber": "5483", "headword": "סוּס", "occurrences": [{"lemmaRaw": "5483", "morphRaw": "HNcmsa"}]}
        self.assertEqual(cli.lint_entry(dict(e)), ["missing"])
        self.assertEqual(cli.lint_entry(dict(e, definitionHe="בעל חיים לרכיבה ולמלחמה.")), [])
        self.assertEqual(cli.lint_entry(dict(e, definitionHe="סוס; בעל חיים.")), ["repeats-headword"])
        self.assertEqual(cli.lint_entry(dict(e, definitionHe="רוכב על הסוסים.")), [])          # plural is not the headword
        self.assertEqual(cli.lint_entry(dict(e, definitionHe="רוכב והסוס.")), ["repeats-headword"])  # prefixes stripped
        self.assertIn("more-than-two-sentences", cli.lint_entry(dict(e, definitionHe="א. ב. ג.")))
        self.assertIn("over-160-chars", cli.lint_entry(dict(e, definitionHe="מילה " * 40)))
        name = {"strongNumber": "5482", "headword": "סְוֵנֵה", "occurrences": [{"lemmaRaw": "5482", "morphRaw": "HNpl"}]}
        self.assertEqual(cli.lint_entry(dict(name, definitionHe="שם מקום.")), ["proper-name-without-context"])
        self.assertEqual(cli.lint_entry(dict(name, definitionHe="עיר בגבול הדרומי של מצרים.")), [])


class EditorialReviewTest(unittest.TestCase):
    """review-sheet / decisions-from-sheet / approve over the same offline fixture."""
    tearDown = EnrichLintTest.tearDown
    run_cli = EnrichLintTest.run_cli

    def setUp(self):
        EnrichLintTest.setUp(self)
        self.run_cli("enrich", "--letter", "ו", "--drafts", str(self.drafts))
        self.decisions = Path(self.tmp.name) / "decisions.txt"
        self.sheet = Path(self.tmp.name) / "sheet.md"

    def entries(self):
        return {e["strongNumber"]: e for e in json.loads(self.letter_file.read_text(encoding="utf-8"))["entries"]}

    def approve(self, text, *extra):
        self.decisions.write_text(text, encoding="utf-8")
        return self.run_cli("approve", "--letter", "ו", "--decisions", str(self.decisions), "--reviewer", "עורך",
                            "--date", "2026-12-08", "--drafts", str(self.drafts), *extra)

    def test_review_sheet_has_one_row_per_entry_and_an_empty_decision_column(self):
        self.run_cli("review-sheet", "--letter", "ו", "--out", str(self.sheet))
        rows = [cli.split_md_row(l) for l in self.sheet.read_text(encoding="utf-8").splitlines() if l.startswith("|")]
        self.assertEqual(rows[0], cli.SHEET_HEADERS)
        self.assertEqual(len(rows), 2 + 2)
        self.assertEqual(rows[2][:5], ["2053", "del", "וָו", "Nc", "2"])
        self.assertEqual(rows[2][5], "a hook")
        self.assertEqual(rows[2][-1], "")

    def test_approve_sets_the_editorial_fields_and_is_idempotent(self):
        self.assertEqual(self.approve("2053|del|approve\n"), 0)
        e = self.entries()["2053"]
        v = e["definitionVerification"]
        self.assertEqual((e["definitionReviewStatus"], v["editoriallyApproved"], v["reviewedBy"], v["reviewedAt"]),
                         ("approved", True, "עורך", "2026-12-08"))
        self.assertFalse(self.entries()["5921"]["definitionVerification"]["editoriallyApproved"])  # no bulk approval
        before = self.letter_file.read_text(encoding="utf-8")
        self.assertEqual(self.approve("2053|del|approve\n"), 0)
        self.assertEqual(self.letter_file.read_text(encoding="utf-8"), before)
        rep = json.loads((self.build / "reports" / "approve-ו.json").read_text(encoding="utf-8"))
        self.assertEqual(rep["counts"], {"unchanged": 1})

    def test_edit_replaces_the_gloss_in_the_letter_and_the_drafts_then_approves(self):
        self.approve("5921|frj|edit|ייתכן שזה מוט עץ המונח בצוואר שור.\n")
        e = self.entries()["5921"]
        self.assertEqual(e["definitionHe"], "ייתכן שזה מוט עץ המונח בצוואר שור.")
        self.assertEqual(e["definitionConfidence"], "uncertain")
        self.assertTrue(e["definitionVerification"]["editoriallyApproved"])
        self.assertIn("5921|frj|ייתכן שזה מוט עץ המונח בצוואר שור.", self.drafts.read_text(encoding="utf-8"))
        self.run_cli("enrich", "--letter", "ו", "--drafts", str(self.drafts))   # unchanged gloss keeps approval
        self.assertTrue(self.entries()["5921"]["definitionVerification"]["editoriallyApproved"])

    def test_enrich_with_a_changed_gloss_drops_the_approval(self):
        self.approve("2053|del|approve\n")
        self.drafts.write_text("2053|del|יתד לתליית יריעות.\n5921|frj|מוט עץ על צוואר בהמת משא.\n", encoding="utf-8")
        self.run_cli("enrich", "--letter", "ו", "--drafts", str(self.drafts))
        self.assertFalse(self.entries()["2053"]["definitionVerification"]["editoriallyApproved"])

    def test_reject_and_uncertain_keep_the_status_and_store_the_note(self):
        self.approve("2053|del|approve\n")
        self.approve("2053|del|reject|הפירוש צר מדי\n5921|frj|uncertain|לבדוק מול BDB\n")
        e, f = self.entries()["2053"], self.entries()["5921"]
        self.assertEqual(e["definitionReviewStatus"], "source-checked-pending-editorial-review")
        self.assertFalse(e["definitionVerification"]["editoriallyApproved"])
        self.assertIn("reject", e["definitionNote"])
        self.assertIn("לבדוק מול BDB", f["definitionNote"])
        self.assertEqual(f["definitionReviewStatus"], "draft")
        self.run_cli("enrich", "--letter", "ו", "--drafts", str(self.drafts))   # the editor's note survives enrich
        self.assertIn("לבדוק מול BDB", self.entries()["5921"]["definitionNote"])

    def test_refuses_open_lint_flags_and_unchecked_strong(self):
        self.assertEqual(self.approve("2053|del|edit|וָו של המשכן.\n"), 1)      # repeats the headword
        self.assertFalse(self.entries()["2053"]["definitionVerification"]["editoriallyApproved"])
        d = json.loads(self.letter_file.read_text(encoding="utf-8"))
        d["entries"][0]["definitionVerification"]["strongSourceChecked"] = False
        self.letter_file.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(self.approve("2053|del|approve\n"), 1)
        self.assertFalse(self.entries()["2053"]["definitionVerification"]["editoriallyApproved"])

    def test_malformed_or_unknown_decisions_write_nothing(self):
        before = self.letter_file.read_text(encoding="utf-8")
        for text in ("2053|del|yes\n", "9999|zz|approve\n", "2053|del|reject\n", "*|*|approve\n"):
            with self.assertRaises(SystemExit):
                self.approve(text)
            self.assertEqual(self.letter_file.read_text(encoding="utf-8"), before)

    def test_decisions_from_sheet(self):
        self.run_cli("review-sheet", "--letter", "ו", "--out", str(self.sheet))
        text = self.sheet.read_text(encoding="utf-8").splitlines()
        text[-2] = text[-2][:-3] + "אשר |"
        text[-1] = text[-1][:-3] + "ערוך: מוט עץ \\| עול |"
        self.sheet.write_text("\n".join(text) + "\n", encoding="utf-8")
        out = Path(self.tmp.name) / "dec.txt"
        self.run_cli("decisions-from-sheet", "--letter", "ו", "--sheet", str(self.sheet), "--out", str(out))
        self.assertEqual(out.read_text(encoding="utf-8"), "2053|del|approve\n5921|frj|edit|מוט עץ | עול\n")
        self.assertEqual(cli.parse_sheet_decision("דחה: לא מדויק"), ("reject", "לא מדויק"))
        with self.assertRaises(ValueError):
            cli.parse_sheet_decision("אולי")


class BuildSiteTest(unittest.TestCase):
    def test_index_has_no_occurrences_and_each_entry_has_a_shard(self):
        with tempfile.TemporaryDirectory() as tmp:
            alpha, out = Path(tmp) / "alphabet", Path(tmp) / "site"
            alpha.mkdir()
            doc = letter_doc()
            doc["entries"][0]["definitionOriginalEnglish"] = {
                "strong": {"source": "s", "meaning": "a hook", "usage": "hook.", "entryId": "H2053", "meaningXml": "x"},
                "bdb": {"entryId": "f.aa.ab", "entryBodyXml": "<w>וָו</w> <def>hook</def>"}}
            (alpha / "ו.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            (out / "ו").mkdir(parents=True)
            (out / "ו" / "9-stale.json").write_text("{}")
            orig, cli.LETTERS = cli.LETTERS, "ו"
            try:
                cli.build_site(alpha, out)
            finally:
                cli.LETTERS = orig
            idx = json.loads((out / "ו" / "index.json").read_text(encoding="utf-8"))
            self.assertEqual(len(idx["entries"]), len(doc["entries"]))
            self.assertNotIn("occurrences", json.dumps(idx))
            self.assertNotIn("entryBodyXml", json.dumps(idx, ensure_ascii=False))
            shard = json.loads((out / "ו" / idx["entries"][0]["shard"]).read_text(encoding="utf-8"))
            self.assertEqual(shard["occurrences"], doc["entries"][0]["occurrences"])
            self.assertEqual(shard["excerpts"]["bdb"]["text"], "וָו hook")
            self.assertFalse((out / "ו" / "9-stale.json").exists())
            self.assertNotIn("lexicon", shard)

    def test_the_extended_entry_goes_into_the_shard_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            alpha, lex, out = Path(tmp) / "alphabet", Path(tmp) / "lexicon", Path(tmp) / "site"
            alpha.mkdir(); lex.mkdir()
            doc = letter_doc(); e = doc["entries"][0]
            (alpha / "ו.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            x = {"strongNumber": e["strongNumber"], "lexiconEntryId": e["lexiconEntryId"], "language": "hebrew", "senses": [{"id": "H1-a.1"}],
                 "related": [{"strongNumber": e["strongNumber"], "lexiconEntryId": e["lexiconEntryId"], "relation": "r"}], "review": {"round": 2}}
            (lex / "ו.json").write_text(json.dumps({"entries": [x]}, ensure_ascii=False), encoding="utf-8")
            orig, cli.LETTERS = cli.LETTERS, "ו"
            try:
                cli.build_site(alpha, out, lex)
            finally:
                cli.LETTERS = orig
            row = json.loads((out / "ו" / "index.json").read_text(encoding="utf-8"))["entries"][0]
            self.assertNotIn("lexicon", row)
            got = json.loads((out / "ו" / row["shard"]).read_text(encoding="utf-8"))["lexicon"]
            self.assertEqual((got["senses"], got["related"][0]["headword"]), (x["senses"], e["headword"]))
            self.assertNotIn("review", got)


class VavPilotOverCachedStreamTest(unittest.TestCase):
    """The ו pilot checks (formerly scripts/*letter_vav*.py and data/letter-vav-*.json), run through
    the CLI over the cached pinned stream. Skipped when build/ has no sources (run fetch-sources, import)."""
    PILOT = {"2051": ("dej", 1), "2052": ("dek", 1), "2053": ("del", 13), "2054": ("dem", 1), "2055": ("deo", 1),
             "2056": ("dep", 1), "2057": ("deq", 1), "2058": ("der", 1), "2059": ("det", 1), "2060": ("deu", 10)}

    @classmethod
    def setUpClass(cls):
        cls.p = cli.paths(cli.ROOT / "build")
        if not (cls.p["tokens"].exists() and (cls.p["lexicon"] / "LexicalIndex.xml").exists()):
            raise unittest.SkipTest("pinned source cache missing in build/")
        cls.by_letter, _, _ = generate_all(cls.p["tokens"], cls.p["lexicon"], cls.p["qere"])

    def test_vav_inventory_is_the_ten_checked_headwords_with_31_tokens(self):
        vav = self.by_letter["ו"]
        self.assertEqual({e["strongNumber"]: (e["lexiconEntryId"], len(e["occurrences"])) for e in vav}, self.PILOT)
        self.assertEqual(sum(len(e["occurrences"]) for e in vav), 31)
        self.assertTrue(all(e["joinMethod"] == "aug-index" for e in vav))

    def test_committed_vav_occurrences_equal_the_generated_ones(self):
        committed = json.loads((cli.ROOT / "data" / "alphabet" / "ו.json").read_text(encoding="utf-8"))
        self.assertEqual([e["occurrences"] for e in committed["entries"]], [e["occurrences"] for e in self.by_letter["ו"]])

    def test_no_conjunction_prefixed_surface_form_becomes_a_vav_entry(self):
        # וַיֹּאמֶר is ו + אמר: it must land under א, never as a ו headword
        self.assertFalse(any(e["strongNumber"] == "559" for e in self.by_letter["ו"]))
        self.assertTrue(any(e["strongNumber"] == "559" for e in self.by_letter["א"]))


class ValidateTest(unittest.TestCase):
    def test_committed_files_validate(self):
        res = cli.validate_all()
        self.assertEqual({k: v for k, v in res.items() if v}, {})

    def test_schema_subset_catches_errors(self):
        v = cli.SchemaValidator()
        schema = v.load("entry.schema.json")
        e = json.loads((cli.ROOT / "data" / "alphabet" / "ו.json").read_text(encoding="utf-8"))["entries"][0]
        self.assertEqual(v.errors(e, schema, "entry.schema.json"), [])
        bad = json.loads(json.dumps(e))
        bad["occurrences"][0]["tokenPosition"] = 0
        bad["occurrences"][0]["readingType"] = "qere"
        bad["definitionConfidence"] = "sure"
        bad["extra"] = 1
        del bad["headword"]
        errs = " | ".join(v.errors(bad, schema, "entry.schema.json"))
        for needle in ("tokenPosition: below minimum", "readingType: 'qere' not in enum", "'sure' not in enum",
                       "unexpected property extra", "missing headword"):
            self.assertIn(needle, errs)

    def test_consistency_checks(self):
        d = json.loads((cli.ROOT / "data" / "alphabet" / "ו.json").read_text(encoding="utf-8"))
        self.assertEqual(cli.letter_consistency_errors(d), [])
        d["entries"][1]["occurrences"].append(d["entries"][0]["occurrences"][0])
        d["entryCount"] = 9
        errs = " | ".join(cli.letter_consistency_errors(d))
        for needle in ("entryCount 9", "totalOccurrences", "occurrenceCount", "duplicate tokenId"):
            self.assertIn(needle, errs)


class AiDecideTest(unittest.TestCase):
    setUp = EditorialReviewTest.setUp
    tearDown = EnrichLintTest.tearDown
    run_cli = EnrichLintTest.run_cli
    entries = EditorialReviewTest.entries

    def decide(self, text):
        self.decisions.write_text(text, encoding="utf-8")
        return self.run_cli("ai-decide", "--letter", "ו", "--decisions", str(self.decisions), "--date", "2026-12-08",
                            "--drafts", str(self.drafts))

    def test_ai_decision_is_labelled_and_never_an_editorial_approval(self):
        self.assertEqual(self.decide("2053|del|approve|BDB; Sefaria; Rashi Exod 26:32\n"
                                     "5921|frj|edit|מוט עץ המונח בצוואר שור.|BDB; Metzudat Zion\n"), 0)
        e, f = self.entries()["2053"], self.entries()["5921"]
        self.assertEqual(e["definitionReviewStatus"], "ai-decided")
        self.assertFalse(e["definitionVerification"]["editoriallyApproved"])
        self.assertEqual(e["definitionVerification"]["aiDecision"]["by"], "Claude (AI)")
        self.assertEqual(f["definitionHe"], "מוט עץ המונח בצוואר שור.")
        self.assertIn("5921|frj|מוט עץ המונח בצוואר שור.", self.drafts.read_text(encoding="utf-8"))
        before = self.letter_file.read_text(encoding="utf-8")
        self.decide("2053|del|approve|BDB; Sefaria; Rashi Exod 26:32\n")             # idempotent
        self.assertEqual(self.letter_file.read_text(encoding="utf-8"), before)
        self.run_cli("enrich", "--letter", "ו", "--drafts", str(self.drafts))         # kept while gloss unchanged
        self.assertEqual(self.entries()["2053"]["definitionReviewStatus"], "ai-decided")

    def test_sources_are_required_and_human_approval_wins(self):
        with self.assertRaises(SystemExit):
            self.decide("2053|del|approve\n")
        EditorialReviewTest.approve(self, "2053|del|approve\n")
        self.decide("2053|del|edit|יתד אחר.|BDB\n")
        e = self.entries()["2053"]
        self.assertEqual((e["definitionReviewStatus"], e["definitionHe"]), ("approved", "קרס או יתד לתליית יריעות המשכן."))


if __name__ == "__main__":
    unittest.main()
