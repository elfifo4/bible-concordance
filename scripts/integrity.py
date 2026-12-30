#!/usr/bin/env python3
"""Integrity of the concordance itself (not of its definitions): report only, never edits data.

  python3 scripts/integrity.py            -> reviews/lexicon-2/integrity.tsv (every finding, one line each)
                                             + a table of counts per check on the terminal
A finding is a question, not a verdict: changing an entry, a Strong number or an occurrence needs its own
evidence and its own PR (occurrences.bin of every installed app depends on them; docs/APP_EXPORT.md).
"""
import re, sys, unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import bdb_full, lexicon  # noqa: E402
from scripts.concordance import FINALS, LETTERS, consonants, letter_path, parse_drafts, paths, read_json, write_text_if_changed  # noqa: E402

OUT = ROOT / "reviews" / "lexicon-2" / "integrity.tsv"
CHECKS = {
    "same-lexeme-two-strong": "אותו מזהה מילוני תחת שני מספרי Strong",
    "same-bdb-article": "ערכים שונים שהם מאמר אחד ב-BDB (כתיב חלופי, או פיצול של Strong)",
    "strong-not-in-index": "מספר Strong של הערך אינו זה שב-LexicalIndex",
    "fallback-join": "הצמדה שנעשתה לפי Strong יחיד ולא לפי AugIndex",
    "shin-dot": "ש בצורת היסוד בלי נקודת שׁ/שׂ",
    "pointing-differs": "ניקוד צורת היסוד שונה מזה שב-BDB",
    "root-mismatch": "עיצורי השורש אינם מתיישבים עם צורת היסוד",
    "mixed-language": "היקרויות עבריות וארמיות באותו ערך",
    "aramaic-label": "ערך ארמי שפירושו אינו נפתח ב״בארמית״, או להפך",
    "bdb-other-entry": "פסוק ש-BDB מביא בערך זה, ובמאגר הוא משויך להומוגרף",
    "bdb-none": "אין מאמר מתאים ב-BDB המלא",
    "unresolved-lemma": "הפניית Strong שאינה משויכת לשום ערך",
    "qere-only": "מילה שקיימת רק בקרי, ולכן אין לה ערך",
    "draft-differs": "הטיוטה שונה מקובץ האות",
}

def bare(w):
    """Pointed letters only, without the marks that dictionaries print inconsistently."""
    s = bdb_full.pointed(w)
    return s.replace("\u05bc", "").replace("\u05ba", "\u05b9").replace("\u05c7", "\u05b8")

def weak_root_fits(root, headword):
    root, head = (consonants(x).translate(FINALS) for x in (root, headword))
    if len(root) == 3 and root[1] == root[2]: root = root[:2]            # כלל -> כל
    root = re.sub("^ל(?=קח)", "", root)
    strong = [c for c in root if c not in "אהוינ"]
    it = iter(head)
    return all(c in it for c in strong) if strong else True

def other_entry(index, recs, m):
    """Verses that BDB cites under this entry, that the entry does not have and a homograph does (and BDB does not
    cite there): either BDB parses the word differently, or MorphHB tagged the wrong homograph."""
    norm = lambda k: consonants(index[k]["headword"]).translate(FINALS)
    same, cited = defaultdict(list), {}
    for k in index:
        same[norm(k)].append(k)
        if m[k]["join"] in ("unique", "manual", "verses"):
            cited[k] = set()
            for _, html in lexicon.bdb_senses(recs[m[k]["rids"][0]]):
                bdb_full.plain(html, lambda v, k=k: (cited[k].add(v), "")[1])
    for k, verses in cited.items():
        for v in sorted(verses - set(index[k]["verses"]) - set(index[k]["qere"])):
            for s in same[norm(k)]:
                if s != k and s in cited and v in index[s]["verses"] and v not in cited[s]:
                    yield k, f"{v} is under {s} {index[s]['headword']}"

def main():
    index, recs, m = lexicon.load_index(), bdb_full.load_records(), lexicon.load_map()
    li = bdb_full.lexical_index(paths(ROOT / "build")["lexicon"])
    rows, by_lex, by_rid = [], defaultdict(list), defaultdict(list)
    add = lambda check, key, detail: rows.append((check, key, index[key]["headword"] if key in index else "", str(index[key]["count"]) if key in index else "", detail))
    for k, x in index.items():
        number, lex = k.split("|")
        by_lex[lex].append(k)
        for r in m[k]["rids"][:1]:
            if m[k]["join"] in ("unique", "manual", "verses"): by_rid[r].append(k)
        d = li.get(lex, {})
        if d.get("strong") and number not in re.findall(r"\d+", d["strong"]): add("strong-not-in-index", k, f"index: {d['strong']}")
        if re.search("ש(?![\u05b0-\u05bc\u05c7]*[\u05c1\u05c2])", unicodedata.normalize("NFD", bdb_full.clean(x["headword"]))): add("shin-dot", k, "")
        if m[k]["join"] == "none": add("bdb-none", k, "")
        elif m[k]["join"] == "unique":
            r = recs[m[k]["rids"][0]]
            if consonants(r["headword"]) == consonants(x["headword"]) and bare(r["headword"]) != bare(x["headword"]):
                add("pointing-differs", k, f"BDB: {r['headword']}")
        root = lexicon.root_of(lex, li)
        if root and not weak_root_fits(root, x["headword"]): add("root-mismatch", k, f"root {root}")
        he, arc = x["langs"].get("H", 0), x["langs"].get("A", 0)
        if he and arc: add("mixed-language", k, f"hebrew {he}, aramaic {arc}")
        if (arc > he) != x["gloss"].startswith("בארמית"): add("aramaic-label", k, x["gloss"][:60])
    for k, detail in other_entry(index, recs, m):
        add("bdb-other-entry", k, detail)
    for ks in by_lex.values():
        if len(ks) > 1:
            for k in ks: add("same-lexeme-two-strong", k, " ".join(o for o in ks if o != k))
    for r, ks in by_rid.items():
        if len(ks) > 1:
            for k in ks: add("same-bdb-article", k, f"{r} {recs[r]['headword']}: " + " ".join(o for o in ks if o != k))
    for letter in LETTERS:
        drafts, _ = parse_drafts(ROOT / "data" / "drafts" / f"{letter}.txt")
        for e in read_json(letter_path(letter))["entries"]:
            if e.get("joinMethod") != "aug-index": add("fallback-join", lexicon.key_of(e), e.get("joinMethod", ""))
            if drafts.get((e["strongNumber"], e["lexiconEntryId"])) != e["definitionHe"]: add("draft-differs", lexicon.key_of(e), "")
    for u in read_json(ROOT / "data" / "alphabet" / "unresolved.json")["entries"]:
        kind = "qere-only" if u["lemmaRef"].startswith("qere:") else "unresolved-lemma"
        rows.append((kind, u["lemmaRef"], "", str(u["tokenCount"]), f"{u.get('exampleVerse')}: {u.get('reason')}"))
    rows.sort(key=lambda r: (list(CHECKS).index(r[0]), -int(r[3] or 0), r[1]))
    write_text_if_changed(OUT, "# check\tentry\theadword\toccurrences\tdetail  (made by scripts/integrity.py; findings, not verdicts)\n"
                          + "".join("\t".join(r) + "\n" for r in rows))
    counts = Counter(r[0] for r in rows)
    for c, he in CHECKS.items():
        print(f"{c}\t{counts[c]}\t{he}")

if __name__ == "__main__":
    main()
