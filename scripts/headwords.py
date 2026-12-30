#!/usr/bin/env python3
"""Pointing of the headwords against the text itself: nouns, adjectives and names whose dictionary form is never the form
the Bible writes for the singular absolute. Findings for a person or a model to judge; nothing is changed here.
Judged corrections live in data/headword-corrections.tsv, which concordance.py applies over the pinned HebrewLexicon.
  python3 scripts/headwords.py [--min 1]"""
import argparse, re, sys, unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.concordance import LETTERS, entry_pos, letter_path, read_json  # noqa: E402

PAUSE = "\u0591\u05c3\u05bd"          # etnahta, sof pasuq, silluq (written as meteg)
KEEP = re.compile("[^א-ת\u05b0-\u05bc\u05c1\u05c2\u05c7 ]")

def bare(w):
    """Letters, vowels, shin dots and inner dagesh. No accents; no dagesh in the first letter (it depends on the word before)."""
    w = KEEP.sub("", unicodedata.normalize("NFD", w.replace("־", " ")).replace("\u05ba", "\u05b9")).strip()
    return re.sub("^([א-ת][\u05c1\u05c2]?)((?:[\u05b0-\u05bb\u05c7])*)\u05bc", r"\1\2", w)

def skeleton(w):
    """The vowels that matter: plene and defective spelling, dagesh and the two kamats signs count as one."""
    w = w.replace("\u05c7", "\u05b8").replace("ו\u05b9", "\u05b9").replace("ו\u05bc", "\u05bb").replace("\u05bc", "")
    w = re.sub("([\u05b4\u05b5\u05b6])י(?![\u05b0-\u05bb])", r"\1", w)
    return re.sub("ך$", "ך\u05b0", w.rstrip("\u05b0"))

def pausal_of(form, head):
    """form differs from head only by a kamats where head has patah or segol (pause, or a construct dictionary form)."""
    return len(form) == len(head) and all(f == h or (f == "\u05b8" and h in "\u05b7\u05b6") for f, h in zip(form, head))

def attested(e):
    """Counter of the unprefixed, unsuffixed singular absolute forms (any form of a name), pausal ones apart."""
    plain, pausal = Counter(), Counter()
    for o in e["occurrences"]:
        if o["readingType"] != "standard": continue
        parts, morphs = o["form"].split("/"), o["morphRaw"][1:].split("/")
        if len(parts) != len(morphs): continue
        for i, m in enumerate(morphs):
            sing = re.fullmatch(r"N[cg][mfb]sa|A[acgo][mfb]sa", m) or m.startswith("Np")
            if sing and not any(x.startswith("S") for x in morphs[i + 1:]):
                (pausal if any(c in parts[i] for c in "\u0591\u05c3") else plain)[bare(parts[i])] += 1
    return plain, pausal

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--min", type=int, default=1); a = ap.parse_args(); n = 0
    for letter in LETTERS:
        for e in read_json(letter_path(letter))["entries"]:
            if re.search("[ ־]", e["headword"].strip()) or entry_pos(e)[-2:-1] == "V": continue
            plain, pausal = attested(e); head = skeleton(bare(e["headword"])); forms = plain or pausal
            if not forms or any(skeleton(f) == head or pausal_of(skeleton(f), head) for f in list(plain) + list(pausal)): continue
            if sum(forms.values()) < a.min: continue
            n += 1
            print(f"{e['strongNumber']}|{e['lexiconEntryId']}\t{e['headword']}\t{len(e['occurrences'])}\t"
                  + "  ".join(f"{f} {c}" for f, c in forms.most_common(3)) + ("" if plain else "  (pausal)"))
    print(n, file=sys.stderr)

if __name__ == "__main__":
    main()
