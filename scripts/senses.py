#!/usr/bin/env python3
"""Pilot: which sense of a word does each occurrence carry? (docs/SENSE_PILOT.md)

  tasks KEY...     build/lexicon/senses/<strong>-<lexId>.txt: the senses and every occurrence with its verse
  score KEY...     compare two independent annotations with each other and with BDB, write data/senses/*.tsv
                   (only what both annotators agree on; everything else stays unresolved) and print the numbers
  judge NAME KEY.. a sheet for a third, blind reader: random agreed assignments of each word (NAME.txt); with --against-bdb also
                   every one that contradicts BDB, mixed in without a mark (which is which: NAME.key.json)
  judged NAME      the count of the reader's verdicts (NAME.out.txt: <key>|<line>|Y, P or N|<better senses>|<why>)

An annotation file (build/lexicon/senses/<strong>-<lexId>.<A|B>.txt) has one line per occurrence:
  <line number>|<sense number, or 2,5 when the verse really allows both, or ? when it cannot be decided>|<h|m|l>
BDB lists verses under its senses. Those lists were never shown to the annotators, so they are an outside check.
"""
import argparse, json, random, sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import bdb_full, lexicon  # noqa: E402
from scripts.concordance import letter_path, read_json, write_text_if_changed  # noqa: E402

WORK, OUT = lexicon.BUILD / "senses", ROOT / "data" / "senses"

def occurrences(key, index):
    e = next(e for e in read_json(letter_path(index[key]["letter"]))["entries"] if lexicon.key_of(e) == key)
    return [(o["tokenId"], o["verseId"], lexicon.stem_of(o, e["strongNumber"]) or "-", o["tokenPosition"]) for o in e["occurrences"]]

def slug(key): return key.replace("|", "-")

def cmd_tasks(args):
    index, verses = lexicon.load_index(), lexicon.verse_texts(); blocks, _ = lexicon.load_lexicon_source()
    WORK.mkdir(parents=True, exist_ok=True)
    for key in args.keys:
        b, rows = blocks[key], occurrences(key, index)
        head = [f"# {key} {index[key]['headword']}: {len(rows)} occurrences. The word itself is marked «»."]
        head += [f"S{s['n']} [{s['stem'] or '-'}] {s['text'] if s['text'] != '=' else b['gloss'] or index[key]['gloss']}" for s in b["senses"]]
        body = []
        for i, (_, v, stem, pos) in enumerate(rows, 1):
            ws = verses[v].split(" "); a = max(0, pos - 14)
            ws[pos - 1] = f"«{ws[pos - 1]}»"
            body.append(f"{i}|{v}|{stem}|{' '.join(ws[a:pos + 13])}")
        write_text_if_changed(WORK / f"{slug(key)}.txt", "\n".join(head + [""] + body) + "\n")
        print(f"{key} {index[key]['headword']}: {len(rows)} occurrences, {len(b['senses'])} senses")

def parse(path, n_rows, valid):
    out, errs = {}, []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"): continue
        p = [x.strip() for x in line.split("|")]
        ids = frozenset() if len(p) > 1 and p[1] == "?" else frozenset(int(x) for x in p[1].split(",")) if len(p) == 3 and p[1].replace(",", "").isdigit() else None
        if len(p) != 3 or not p[0].isdigit() or ids is None or p[2] not in "hml" or not ids <= valid: errs.append(line); continue
        out[int(p[0])] = (ids, p[2])
    errs += [f"line {i} missing" for i in range(1, n_rows + 1) if i not in out]
    return out, errs

def benchmark(key, b):
    """{verse: senses} from BDB: verses BDB lists under a tag that exactly one of our senses cites."""
    recs, owner = bdb_full.load_records(), defaultdict(set)
    for s in b["senses"]:
        for t in s["sources"]:
            if t.startswith("B") and t not in ("B", "BA"): owner[t].add(s["n"])
    gold = defaultdict(set)
    for rid in lexicon.load_map()[key]["rids"][:1]:
        for tag, html in lexicon.bdb_senses(recs[rid]):
            if len(owner.get(tag, ())) != 1: continue
            for r in bdb_full.A_REF.finditer(html):
                v = bdb_full.verse_id(r.group(1))
                if v: gold[v] |= owner[tag]
    return gold

def kappa(pairs):
    n = len(pairs); po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[c] * cb[c] for c in ca) / n / n
    return (po - pe) / (1 - pe) if pe < 1 else 1.0

def third_reader():
    """{(key, line): senses} where the blind reader called the agreed sense only defensible (P) or wrong (N)."""
    out = {}
    for f in sorted(WORK.glob("judge*.out.txt")):
        for l in f.read_text(encoding="utf-8").splitlines():
            p = l.split("|")
            if len(p) >= 5 and p[3] in "PN": out["|".join(p[:2]), int(p[2])] = (p[3], p[4])
    return out

def cmd_score(args):
    index = lexicon.load_index(); blocks, _ = lexicon.load_lexicon_source(); rows, bad, third = [], 0, third_reader()
    for key in args.keys:
        b, occ = blocks[key], occurrences(key, index)
        valid = {s["n"] for s in b["senses"]}; stem_of_sense = {s["n"]: s["stem"] for s in b["senses"]}
        (A, ea), (B, eb) = (parse(WORK / f"{slug(key)}.{w}.txt", len(occ), valid) for w in "AB")
        for w, errs in (("A", ea), ("B", eb)):
            if errs: print(f"{key}.{w}: {len(errs)} errors, e.g. {errs[:3]}"); bad += 1
        if ea or eb: continue
        per_verse = Counter(v for _, v, _, _ in occ); gold = benchmark(key, b)
        both = both_hit = single = single_hit = 0; lines, resolved, multi = [], 0, 0
        for i, (tok, v, stem, _) in enumerate(occ, 1):
            (sa, ca), (sb, cb) = A[i], B[i]
            agreed = sa == sb and sa
            conf = "high" if agreed and ca == cb == "h" else "medium" if agreed and "l" not in (ca, cb) else "low" if agreed else ""
            verdict, better = third.get((key, i), ("", ""))
            if agreed and verdict == "N": agreed = conf = ""
            elif agreed and verdict: conf = "low"
            note = "" if agreed else f"A:{','.join(map(str, sorted(sa))) or '?'} B:{','.join(map(str, sorted(sb))) or '?'}"
            if verdict: note = f"{note} C:{better}".strip()
            if agreed: resolved += 1; multi += len(sa) > 1
            lines.append("\t".join([tok, v, ",".join(lexicon.sense_id(key, n) for n in sorted(sa)) if agreed else "", conf or "unresolved", note]))
            g = gold.get(v)
            if g and per_verse[v] == 1 and all(stem_of_sense[n] in (None, stem) for n in g):   # one occurrence in the verse: the list speaks of it
                for s in (sa, sb): single += 1; single_hit += bool(s & g)
                if agreed: both += 1; both_hit += bool(sa & g)
        pairs = [(tuple(sorted(A[i][0])), tuple(sorted(B[i][0]))) for i in A]
        write_text_if_changed(OUT / f"{slug(key)}.tsv", f"# {key} {index[key]['headword']}. tokenId, verse, senseIds, confidence, disagreement. "
                              "Two independent AI annotations; only their agreement is recorded. Not human-reviewed.\n" + "\n".join(lines) + "\n")
        rows.append([index[key]["headword"], len(occ), len(valid), f"{100 * sum(a == c for a, c in pairs) / len(pairs):.0f}%", f"{kappa(pairs):.2f}",
                     f"{100 * resolved / len(occ):.0f}%", multi, both, f"{100 * both_hit / both:.0f}%" if both else "-", f"{100 * single_hit / single:.0f}%" if single else "-"])
    head = ["ערך", "היקרויות", "משמעויות", "הסכמה בין המסווגים", "קאפא", "שויכו", "שיוך כפול", "פסוקי ביקורת מ-BDB", "התאמה ל-BDB (מוסכמים)", "התאמה ל-BDB (מסווג יחיד)"]
    print("| " + " | ".join(head) + " |\n|" + "---|" * len(head)); [print("| " + " | ".join(map(str, r)) + " |") for r in rows]
    return 1 if bad else 0

def against_bdb(key, b, rows, stems):
    """line numbers of agreed assignments that no BDB list for that verse supports (the same verses `score` counts)"""
    gold, per_verse, stem_of = benchmark(key, b), Counter(r[1] for r in rows), {s["n"]: s["stem"] for s in b["senses"]}
    return [i for i, r in enumerate(rows, 1) if r[2] and per_verse[r[1]] == 1 and (g := gold.get(r[1])) and all(stem_of[n] in (None, stems[i - 1]) for n in g)
            and not g & {int(x.rsplit(".", 1)[1]) for x in r[2].split(",")}]

def cmd_judge(args):
    kinds = {}; index = lexicon.load_index(); blocks, _ = lexicon.load_lexicon_source(); out = ["# For each line: does the sense written after => fit the marked word «» in this verse?"]
    for key in args.keys:
        sheet = (WORK / f"{slug(key)}.txt").read_text(encoding="utf-8").splitlines()
        rows = [l.split("\t") for l in (OUT / f"{slug(key)}.tsv").read_text(encoding="utf-8").splitlines()[1:]]
        lines = {int(l.split("|")[0]): l for l in sheet if l.split("|")[0].isdigit()}
        ok = [i for i, r in enumerate(rows, 1) if r[2]]; pick = random.Random(f"{args.name} {key}").sample(ok, min(args.n, len(ok))); picked = set(pick)
        contra = set(against_bdb(key, blocks[key], rows, [o[2] for o in occurrences(key, index)])) if args.against_bdb else set()
        if args.against_bdb: pick = sorted(picked | contra)
        kinds.update({f"{key}|{i}": ("random " if i in picked else "") + ("bdb" if i in contra else "") for i in pick})
        out += ["", f"## {key} {index[key]['headword']}"] + [l for l in sheet if l.startswith("S")] + [""]
        out += [f"{key}|{lines[i]} => " + ",".join("S" + x.rsplit(".", 1)[1] for x in rows[i - 1][2].split(",")) for i in pick]
    if args.against_bdb: (WORK / f"{args.name}.key.json").write_text(json.dumps(kinds, indent=0), encoding="utf-8")
    (WORK / f"{args.name}.txt").write_text("\n".join(out) + "\n", encoding="utf-8"); print(sum(" => S" in l for l in out), "assignments")

def cmd_judged(args):
    got = defaultdict(Counter)
    f = WORK / f"{args.name}.key.json"; kinds = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    for l in (WORK / f"{args.name}.out.txt").read_text(encoding="utf-8").splitlines():
        p = l.split("|")
        if len(p) >= 4 and p[3] in ("Y", "P", "N"):
            for k in ("|".join(p[:2]), "all", *(f"all, {x}" for x in kinds.get("|".join(p[:3]), "").split())): got[k][p[3]] += 1
    for k, c in got.items(): print(k, dict(c))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("tasks", cmd_tasks), ("score", cmd_score)):
        c = sub.add_parser(name); c.add_argument("keys", nargs="+"); c.set_defaults(fn=fn)
    c = sub.add_parser("judge"); c.add_argument("name"); c.add_argument("keys", nargs="+"); c.add_argument("-n", type=int, default=30); c.add_argument("--against-bdb", action="store_true"); c.set_defaults(fn=cmd_judge)
    c = sub.add_parser("judged"); c.add_argument("name"); c.set_defaults(fn=cmd_judged)
    a = ap.parse_args(); sys.exit(a.fn(a) or 0)
