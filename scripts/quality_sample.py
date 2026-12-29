#!/usr/bin/env python3
"""Before / after comparison of the concise glosses on a fixed, stratified sample, judged blind. (docs/LEXICON_REPORT.md)

  sample   build/lexicon/quality/sheet-<n>.txt: per entry the sources and two glosses, X and Y; which one is new is hidden
           in key.json (move it away while the judges work). Entries whose gloss did not change are shown once (X only).
           The glosses of homographs are cut out of the sources: they are from after the revision and show its style.
  score    reads quality/<judge>-<n>.txt and prints the table. The judges are AI agents: this is not a human measurement.
           Fixed before any verdict was seen: new and old are compared by the sum of the five axes, averaged over the judges;
           pairs whose lengths differ by at most 25% are also counted apart, since the new glosses are longer on average.

A verdict line: strong|lexId|X or Y|correct|complete|biblical|clear|doubt  with 1-5 in each, then a second line for Y.
"""
import argparse, json, math, random, re, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import lexicon  # noqa: E402

DIR, SEED = lexicon.BUILD / "quality", 28122026
AXES = ("נכונות", "שלמות", "התאמה ללשון המקרא", "בהירות", "טיפול בספק")

def strata(index, blocks, ledger, shared):
    out = defaultdict(list)
    for k, x in index.items():
        t = lexicon.tier(k, x, shared)
        if x["count"] >= 100 and "Np" not in x["pos"]: out["שכיחות"].append(k)
        if t == "6-names": out["שמות"].append(k)
        if t == "7-aramaic": out["ארמית"].append(k)
        if t == "4-homographs": out["הומוגרפים"].append(k)
        if t == "8-rare": out["נדירות"].append(k)
        if blocks[k]["verdict"] == "uncertain": out["מסופקות"].append(k)
        if blocks[k]["gloss"] and blocks[k]["gloss"] != ledger[k]["old"]: out["פירוש ששונה (מכל הסוגים)"].append(k)
    return out

def cmd_sample(a):
    ctx, ledger = lexicon.context(), lexicon.load_ledger(); index = ctx["index"]; blocks, _ = lexicon.load_lexicon_source()
    rnd, key, items, seen = random.Random(SEED), {}, [], set()
    for name, ks in strata(index, blocks, ledger, ctx["shared"]).items():
        pool = sorted(k for k in ks if k not in seen)
        for k in rnd.sample(pool, a.changed if name.startswith("פירוש") else a.each):
            seen.add(k); old, new = ledger[k]["old"], blocks[k]["gloss"] or ledger[k]["old"]; flip = rnd.random() < .5
            key[k] = {"stratum": name, "changed": old != new, "len": [len(old), len(new)], "X": "same" if old == new else "new" if flip else "old"}
            d = lexicon.dossier(k, dict(index[k], gloss="(hidden)"), ctx)
            d = re.sub(r"(?m)^homographs: .*$", lambda m: "homographs: " + ", ".join(re.findall(r"\d+\|[a-z]{3} [^\s=;]+", m.group())), d)
            d = d[:a.cap] + ("\n[cut]" if len(d) > a.cap else "")
            items.append((k, d + "\n--- X: " + (new if flip or old == new else old) + ("" if old == new else "\n--- Y: " + (old if flip else new))))
    rnd.shuffle(items); DIR.mkdir(parents=True, exist_ok=True); n = -(-len(items) // a.sheets)
    for i in range(a.sheets):
        (DIR / f"sheet-{i + 1}.txt").write_text("\n\n".join(t for _, t in items[i * n:(i + 1) * n]) + "\n", encoding="utf-8")
    (DIR / "key.json").write_text(json.dumps(key, ensure_ascii=False), encoding="utf-8"); print(len(items), "entries,", a.sheets, "sheets")

def cmd_score(a):
    DIR = Path(a.dir)
    key, got = json.loads((DIR / "key.json").read_text(encoding="utf-8")), defaultdict(list)
    for f in sorted(DIR.glob("judge*-*.txt")):
        for line in f.read_text(encoding="utf-8").splitlines():
            p = [x.strip() for x in line.split("|")]
            if len(p) < 8 or p[2] not in "XY": continue
            k = f"{p[0]}|{p[1]}"; m = key[k]; v = [int(x) for x in p[3:8]]
            if m["X"] == "same": got[k, "old"].append(v); got[k, "new"].append(v)
            else: got[k, m["X"] if p[2] == "X" else {"new": "old", "old": "new"}[m["X"]]].append(v)
    mean = lambda ks, w, i: sum(sum(v[i] for v in got[k, w]) / len(got[k, w]) for k in ks) / len(ks)
    groups = defaultdict(list)
    for k, m in key.items():
        if got.get((k, "old")) and got.get((k, "new")):
            groups[m["stratum"]].append(k)
            if m["changed"]: groups["כל מה ששונה במדגם"].append(k)
            if not m["stratum"].startswith("פירוש"): groups["כל המדגם המייצג"].append(k)
    print("| קבוצה | ערכים | " + " | ".join(AXES) + " |\n|" + "---|" * (len(AXES) + 2))
    for g, ks in groups.items():
        print(f"| {g} | {len(ks)} | " + " | ".join(f"{mean(ks, 'old', i):.2f} → {mean(ks, 'new', i):.2f}" for i in range(5)) + " |")
    ch = groups["כל מה ששונה במדגם"]; tot = lambda k, w: sum(map(sum, got[k, w])) / len(got[k, w])
    print(f"\nבין {len(ch)} הפירושים ששונו: החדש עדיף ב-{sum(tot(k, 'new') > tot(k, 'old') for k in ch)}, שווים {sum(tot(k, 'new') == tot(k, 'old') for k in ch)}, הישן עדיף ב-{sum(tot(k, 'new') < tot(k, 'old') for k in ch)}")
    near = [k for k in ch if abs(key[k]["len"][0] - key[k]["len"][1]) <= .25 * max(key[k]["len"])]
    for name, ks in (("כל הזוגות", ch), ("זוגות באורך דומה (הפרש עד 25%)", near)):
        w, l = sum(tot(k, "new") > tot(k, "old") for k in ks), sum(tot(k, "new") < tot(k, "old") for k in ks); n = w + l
        p = min(1, 2 * sum(math.comb(n, i) for i in range(max(w, l), n + 1)) / 2 ** n) if n else 1
        print(f"{name}: {len(ks)}; חדש {w}, ישן {l}, שווים {len(ks) - n}; מבחן סימן דו-צדדי p={p:.2g}")
    two = [k for k in ch if len(got[k, "new"]) == 2 == len(got[k, "old"])]
    d = lambda k, j: (sum(got[k, "new"][j]) > sum(got[k, "old"][j])) - (sum(got[k, "new"][j]) < sum(got[k, "old"][j]))
    print(f"שני השופטים: אותה הכרעה ב-{sum(d(k, 0) == d(k, 1) for k in two)} מתוך {len(two)}; הכרעות הפוכות {sum(d(k, 0) * d(k, 1) < 0 for k in two)}")
    miss = [k for k, m in key.items() if len(got.get((k, "new"), [])) != 2 or len(got.get((k, "old"), [])) != 2]
    print("entries without two verdicts:", len(miss), *miss[:10])
    for k in ch:
        if tot(k, "new") < tot(k, "old"): print("  old better:", k, tot(k, "old"), tot(k, "new"))
    low = [k for k in key if got.get((k, "new")) and min(sum(v[0] for v in got[k, "new"]) / len(got[k, "new"]), 5) < 4]
    print("correctness of the new gloss under 4:", *low)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("sample"); c.add_argument("--each", type=int, default=20); c.add_argument("--changed", type=int, default=60)
    c.add_argument("--sheets", type=int, default=2); c.add_argument("--cap", type=int, default=3800); c.set_defaults(fn=cmd_sample)
    c = sub.add_parser("score"); c.add_argument("--dir", default=str(DIR), help="reviews/lexicon-2/quality holds the verdicts of 2026-12-30"); c.set_defaults(fn=cmd_score)
    a = ap.parse_args(); a.fn(a)
