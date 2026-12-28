#!/usr/bin/env python3
"""Hebrew verse references written inside the prose of an entry (G, N, P meaning, S text): does the word occur there?

  python3 scripts/note_refs.py [--letter א]     -> one line per reference whose verse does not hold the entry

`lexicon.py check` already refuses a wrong verse in the verse column. This covers the references that a reader sees
in the text itself (״איוב ב׳, ט׳״), where a slip in the chapter numbering of a source would otherwise pass.
A line is a question: a note may cite another word's verse on purpose.
"""
import argparse, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import lexicon  # noqa: E402
from scripts.app_export import BOOKS, GEMATRIA  # noqa: E402

NAMES = {he: osis for osis, _, he in BOOKS} | {"ישעיה": "Isa", "ירמיה": "Jer", "תהילים": "Ps", "שיר השירים": "Song"}
GERSH = "[׳״'\"]"
NUM = rf"(?:[א-ת]{{1,3}}{GERSH}[א-ת]?|[א-ת]{{1,2}}{GERSH})"
BOOK = "|".join(sorted((re.escape(n) + ("׳" if re.search(" [אב]$", n) else "") for n in NAMES), key=len, reverse=True))
REF = re.compile(rf"(?<![א-ת])[ובלכמש]{{0,2}}({BOOK})\s+({NUM}),\s*({NUM})")

def number(s):
    return sum(GEMATRIA[c] for c in s if c in GEMATRIA)

def refs_in(text):
    for m in REF.finditer(text):
        yield f"{NAMES[m[1].rstrip('׳')]}.{number(m[2])}.{number(m[3])}", m[0]

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--letter"); a = ap.parse_args()
    index, verses = lexicon.load_index(), lexicon.verse_texts(); blocks, _ = lexicon.load_lexicon_source()
    seen = bad = 0
    for k, b in blocks.items():
        x = index[k]
        if a.letter and x["letter"] != a.letter: continue
        own = set(x["verses"]) | set(x["qere"])
        for kind, text in [("G", b["gloss"] or ""), *(("S", s["text"]) for s in b["senses"]), *(("N", n) for n in b["notes"]), *(("P", p["meaning"]) for p in b["phrases"])]:
            for ref, shown in refs_in(text):
                seen += 1
                if ref in own: continue
                bad += 1
                near = sorted(v for v in own if v.rsplit(".", 1)[0] == ref.rsplit(".", 1)[0])
                print(f"{k}\t{x['headword']}\t{kind}\t{shown}\t{ref}{'' if ref in verses else ' (no such verse)'}\tin this chapter: {' '.join(near[:4]) or '-'}")
    print(f"{seen} references, {bad} to a verse without the word")

if __name__ == "__main__":
    main()
