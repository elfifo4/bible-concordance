#!/usr/bin/env python3
"""Third pass over the concise glosses only: does each say what its own extended entry already knows? (docs/LEXICON_REPORT.md)

  make      build/lexicon/gloss/batch-NN.txt: (a) glosses that were never changed, of entries that are not names and have two
            senses or more; (b) crowded glosses of frequent words; (c) entries the blind judges of reviews/lexicon-2/quality marked.
  check     verdict files of the writers (out-NN.txt) or, with --review, of the reviewers (rev-NN.txt)
  review    sheets with every proposed change for a second, separate agent: review-NN.txt
  collect   writers' proposals as the reviewers left them -> data/lexicon, ledger, second-review.txt. Then lexicon.py apply, build, report.

Verdict lines:  OK|strong|lexId            G|strong|lexId|<new gloss>|<type>|<severity>|<what was lacking>
Reviewers also: BACK|strong|lexId|<why>    (the gloss as it was is better)
The senses, verses and ids of the extended entry are never touched here.
"""
import argparse, copy, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import lexicon as L  # noqa: E402

DIR, QUALITY = L.BUILD / "gloss", L.ROOT / "reviews" / "lexicon-2" / "quality"
LONG_FREQUENT, FREQUENT, LONG = 125, 60, 155

def judges_remarks():
    """{key: [remarks]} for the gloss now in force, where a blind judge gave less than 5 in anything but took off for a stated reason."""
    key, out = L.read_json(QUALITY / "key.json"), {}
    for f in sorted(QUALITY.glob("judge*-*.txt")):
        for line in f.read_text(encoding="utf-8").splitlines():
            p = [x.strip() for x in line.split("|")]; k = f"{p[0]}|{p[1]}"; shown = key[k]["X"]
            now = shown == "same" or (shown == "new") == (p[2] == "X")
            if now and len(p) > 8 and p[8] and min(map(int, p[3:8])) <= 4: out.setdefault(k, []).append(p[8])
    return out

def select(index, blocks, ledger):
    remarks, out = judges_remarks(), {}
    for k, x in index.items():
        name = any(p.startswith(("Np", "Ng")) for p in x["pos"]); n = len(blocks[k]["senses"]); size = len(x["gloss"])
        if x["gloss"] == ledger[k]["old"] and not name and n >= 2: out[k] = "senses"
        elif not name and (size > LONG or (x["count"] >= FREQUENT and size > LONG_FREQUENT)): out[k] = "crowded"
        elif len(remarks.get(k, [])) == 2: out[k] = "judged"
    return out, remarks

def sheet(k, x, b, why, remarks):
    head = f"## {k}|{x['headword']}|{x['mainPos']}|n={x['count']}|{'crowded' if why == 'crowded' else why}"
    body = [l for l in L.render_block(k, b).split("\n") if l[:2] in ("S|", "P|", "N|")]
    return "\n".join([head, f"NOW: {x['gloss']}"] + [f"JUDGE: {r}" for r in remarks.get(k, [])] + body)

def parts(items, count):
    total, out, size = sum(len(t) for _, t in items), [[]], 0
    for k, t in items:
        if size >= total / count and len(out) < count: out.append([]); size = 0
        out[-1].append((k, t)); size += len(t)
    return out

def write_batches(prefix, items, count):
    DIR.mkdir(parents=True, exist_ok=True); manifest = {}
    for i, part in enumerate(parts(items, count), 1):
        (DIR / f"{prefix}-{i:02d}.txt").write_text("\n\n".join(t for _, t in part) + "\n", encoding="utf-8")
        manifest[f"{i:02d}"] = [k for k, _ in part]
    L.write_json_if_changed(DIR / f"{prefix}.json", manifest)
    print(prefix, sum(map(len, manifest.values())), "entries:", " ".join(f"{i}:{len(v)}" for i, v in manifest.items()))

def cmd_make(a):
    index, ledger = L.load_index(), L.load_ledger(); blocks, _ = L.load_lexicon_source()
    chosen, remarks = select(index, blocks, ledger) if not a.terms else ({k: "terms" for k, x in index.items() if re.search(a.terms, x["gloss"])}, {})
    for why in ("senses", "crowded", "judged", "terms"): print(why, sum(v == why for v in chosen.values()))
    write_batches("batch", [(k, sheet(k, index[k], blocks[k], w, remarks)) for k, w in chosen.items()], a.batches)

def read_verdicts(path, index, blocks, want, review=False):
    got, errs = {}, []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"): continue
        p = [x.strip() for x in line.split("|")]; k = "|".join(p[1:3])
        if k not in want: errs.append(f"{path.name}:{n}: {k} is not in this batch"); continue
        if k in got: errs.append(f"{path.name}:{n}: {k} twice")
        if p[0] == "OK": got[k] = ("OK",)
        elif p[0] == "BACK" and review and len(p) >= 4: got[k] = ("BACK", "|".join(p[3:]))
        elif p[0] == "G" and len(p) == 7:
            got[k] = ("G", *p[3:]); b = copy.deepcopy(blocks[k]); b["gloss"] = p[3]
            b["verdict"] = "uncertain" if b["verdict"] == "uncertain" else "edit"; b["findings"].append(dict(type=p[4], severity=p[5], what=p[6]))
            errs += L.check_block(k, b, index)
            if p[3] == index[k]["gloss"] and not review: errs.append(f"{k} the new gloss equals the old one: write OK")
            if not p[6]: errs.append(f"{k} no reason")
        else: errs.append(f"{path.name}:{n}: bad line {line[:60]}")
    errs += [f"no verdict for {k} {index[k]['headword']}" for k in want if k not in got]
    return got, errs

def load_all(prefix, manifest, index, blocks, review=False):
    out, errs = {}, []
    for i, want in L.read_json(DIR / f"{manifest}.json").items():
        f = DIR / f"{prefix}-{i}.txt"
        if not f.exists(): errs.append(f"missing {f.name}"); continue
        got, e = read_verdicts(f, index, blocks, want, review); out.update(got); errs += e
    return out, errs

def cmd_check(a):
    index = L.load_index(); blocks, _ = L.load_lexicon_source(); bad = 0
    for i in a.numbers:
        f = DIR / f"{'rev' if a.review else 'out'}-{i}.txt"; want = L.read_json(DIR / ("review.json" if a.review else "batch.json"))[i]
        got, errs = read_verdicts(f, index, blocks, want, a.review); bad += len(errs)
        for e in errs[:40]: print("  " + e)
        print(f"{f.name}: {sum(v[0] == 'OK' for v in got.values())} OK, {sum(v[0] == 'G' for v in got.values())} new, "
              f"{sum(v[0] == 'BACK' for v in got.values())} back, of {len(want)}; {len(errs)} errors")
    return 1 if bad else 0

def cmd_review(a):
    index = L.load_index(); blocks, _ = L.load_lexicon_source(); out, errs = load_all("out", "batch", index, blocks)
    if errs: raise SystemExit("\n".join(errs[:20]))
    items = []
    for k, v in out.items():
        if v[0] != "G": continue
        body = [l for l in L.render_block(k, blocks[k]).split("\n") if l[:2] in ("S|", "P|", "N|")]
        items.append((k, "\n".join([f"## {k}|{index[k]['headword']}|{index[k]['mainPos']}|n={index[k]['count']}",
                                    f"NOW: {index[k]['gloss']}", f"NEW: {v[1]}", f"WHY: {v[4]}"] + body)))
    write_batches("review", items, a.batches)

def cmd_collect(a):
    index, ledger = L.load_index(), L.load_ledger(); blocks, _ = L.load_lexicon_source()
    out, e1 = load_all("out", "batch", index, blocks); rev, e2 = load_all("rev", "review", index, blocks, True)
    if e1 or e2: raise SystemExit("\n".join((e1 + e2)[:20]))
    kept, n = L.SECOND.read_text(encoding="utf-8").splitlines(), dict(ok=0, changed=0, corrected=0, back=0)
    for k, v in out.items():
        if v[0] == "OK": n["ok"] += 1; kept.append(f"gloss-ok|{k}|"); continue
        r = rev[k]
        if r[0] == "BACK": n["back"] += 1; kept.append(f"gloss-back|{k}|{r[1]}"); continue
        if r[0] == "G": v = r; n["corrected"] += 1
        _, gloss, kind, severity, why = v
        if gloss == index[k]["gloss"]: n["back"] += 1; kept.append(f"gloss-back|{k}|{why}"); continue
        b = blocks[k]
        if index[k]["gloss"] == ledger[k]["old"]:      # W lines describe the gloss from before round 2, not our own wording
            b["findings"].append(dict(type=kind, severity=severity, what=why))
        b["gloss"] = gloss; b["verdict"] = "uncertain" if b["verdict"] == "uncertain" else "edit"
        ledger[k]["verdict"], ledger[k]["second"] = b["verdict"], "fixed"
        n["changed"] += 1; kept.append(f"gloss-fix|{k}|{kind}|{severity}|{why}")
    L.write_lexicon_source(blocks, index); L.write_ledger(ledger, index)
    L.write_text_if_changed(L.SECOND, "\n".join(kept) + "\n"); print(n)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--round", default="gloss", help="work folder under build/lexicon"); sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("make"); c.add_argument("--batches", type=int, default=16)
    c.add_argument("--terms", help="instead: every gloss that matches this pattern (grammar terms a layman does not know)"); c.set_defaults(fn=cmd_make)
    c = sub.add_parser("check"); c.add_argument("numbers", nargs="+"); c.add_argument("--review", action="store_true"); c.set_defaults(fn=cmd_check)
    c = sub.add_parser("review"); c.add_argument("--batches", type=int, default=6); c.set_defaults(fn=cmd_review)
    sub.add_parser("collect").set_defaults(fn=cmd_collect)
    a = ap.parse_args(); DIR = L.BUILD / a.round; sys.exit(a.fn(a))
