#!/usr/bin/env python3
"""The extended lexicon: full sense inventories next to the concise app glosses.

Two texts per entry, one source each:
  data/drafts/<letter>.txt     the concise gloss (what app/v1 and the site's list show)
  data/lexicon/<letter>.txt    the extended entry: every attested sense, with verses, sources and certainty

data/lexicon/<letter>.txt is the canonical, reviewable source; `build` compiles it (plus facts computed
from MorphHB and the LexicalIndex: language, part of speech, gender, stems, root, homographs) into
data/lexicon/json/<letter>.json. Nothing here touches occurrences, token ids or app/v1.

  dossier            build/lexicon/batches/*.txt, the research files a reviewer reads (batched by priority)
  check FILE...      validate reviewer output (format, stems, verses that must belong to the entry, sources)
  collect FILE...    merge checked blocks into data/lexicon/<letter>.txt
  build              compile data/lexicon/json/*.json + the progress ledger (idempotent)
  apply              push changed concise glosses into data/drafts and data/alphabet (ai-decided, never approved)
  bdb KEY            the whole BDB text of an entry;   occ KEY [--stem S]   its verses;   verse REF   one verse

Block format (docs/LEXICON_FORMAT.md):
  @strong|lexId|ok|edit|uncertain
  G|concise gloss                                  (edit only)
  S|n|stem or -|c|p|d (+f figurative)|sense, or = for "same as the concise gloss"|verses|sources
  P|phrase|meaning|verses        N|dispute or doubt        R|strong|lexId|relation        X|n|retired sense: reason
  W|type|critical|major|minor|what was wrong
"""
import argparse, json, re, sys, unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import bdb_full  # noqa: E402
from scripts.concordance import (HEDGES, LETTERS, Sources, consonants, entry_pos, iter_tokens, letter_path,  # noqa: E402
                                 is_name, lint_entry, morph_pos, paths, read_json, repeats_headword, write_json_if_changed,
                                 write_text_if_changed)

BUILD = ROOT / "build" / "lexicon"
SRC = ROOT / "data" / "lexicon"
STEMS_HE = {"q": "qal", "N": "niphal", "p": "piel", "P": "pual", "h": "hiphil", "H": "hophal", "t": "hithpael", "o": "polel",
            "O": "polal", "r": "hithpolel", "m": "poel", "M": "poal", "k": "palel", "K": "pulal", "Q": "qal-passive",
            "l": "pilpel", "L": "polpal", "f": "hithpalpel", "D": "nithpael", "j": "pealal", "i": "pilel", "u": "hothpaal",
            "c": "tiphil", "v": "hishtaphel", "w": "nithpalel", "y": "nithpoel", "z": "hithpoel"}
STEMS_ARC = {"q": "peal", "Q": "peil", "u": "hithpeel", "p": "pael", "P": "ithpaal", "M": "hithpaal", "a": "aphel", "h": "haphel",
             "s": "saphel", "e": "shaphel", "H": "hophal", "i": "ithpeel", "t": "hishtaphel", "v": "ishtaphel", "w": "hithaphel",
             "o": "polel", "z": "ithpoel", "r": "hithpolel", "f": "hithpalpel", "b": "hephal", "c": "tiphel", "m": "poel",
             "l": "palpel", "L": "ithpalpel", "O": "ithpolel", "G": "ittaphal"}
VERDICTS = ("ok", "edit", "uncertain")
FINDINGS = ("wrong", "missing-sense", "vague", "circular", "modern", "unsupported", "missing-doubt", "unclear", "grammar", "other")
SEVERITIES = ("critical", "major", "minor")
CERTAINTY = {"c": "certain", "p": "probable", "d": "disputed"}
SOURCE = re.compile(r"^(B[\w.()]*|BA[\w.()]*|S|J|K|OCC|(Rashi|Radak|IbnEzra|MetzudatZion|MetzudatDavid|Ralbag|Malbim|Ramban|Onkelos|Steinsaltz)(@[1-3]?[A-Z][a-z]+\.\d+\.\d+)?)$")
CONCISE_MAX, CONCISE_MAX_POLYSEMOUS = 160, 220

# ------------------------------------------------------------------- corpus

def all_entries():
    for letter in LETTERS:
        for e in read_json(letter_path(letter))["entries"]:
            e["_letter"] = letter
            yield e

def key_of(e):
    return f"{e['strongNumber']}|{e['lexiconEntryId']}"

def stem_of(occ, number):
    code = morph_pos(occ, number)
    arc, code = code.startswith("A:"), code.removeprefix("A:")
    return (STEMS_ARC if arc else STEMS_HE).get(code[1:2]) if code[:1] == "V" else None

def segment(occ, number):
    """The full morph code of the segment that carries this lemma ('Ncfsa')."""
    lem, morph = (occ.get("lemmaRaw") or "").split("/"), occ.get("morphRaw") or ""
    if not morph:
        return "", ""
    segs = morph[1:].split("/")
    idx = next((i for i, s in enumerate(lem) if re.match(r"\s*0*" + number + r"\b", s)), len(lem) - 1)
    return morph[0], segs[idx] if idx < len(segs) else segs[-1]

def index_path():
    return BUILD / "index.json"

def build_index():
    """One small file with everything check/build need per entry, so they never load the 158 MB letter files."""
    BUILD.mkdir(parents=True, exist_ok=True)
    out = build_index_from({l: read_json(letter_path(l)) for l in LETTERS})
    index_path().write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out

def build_index_from(letter_files):
    out = {}
    for e in (dict(e, _letter=l) for l, d in letter_files.items() for e in d["entries"]):
        n = e["strongNumber"]
        langs, stems, genders, pos = Counter(), Counter(), Counter(), Counter()
        by_stem = defaultdict(list)
        for o in e["occurrences"]:
            lang, seg = segment(o, n)
            langs[lang] += 1
            pos[morph_pos(o, n).removeprefix("A:")] += 1
            st = stem_of(o, n)
            if st:
                stems[st] += 1; by_stem[st].append(o["verseId"])
            if seg[:2] in ("Nc", "Ng") and len(seg) > 2 and seg[2] in "mfbc":
                genders[seg[2]] += 1
        out[key_of(e)] = {"letter": e["_letter"], "headword": e["headword"], "gloss": e["definitionHe"], "count": len(e["occurrences"]),
                          "verses": list(dict.fromkeys(o["verseId"] for o in e["occurrences"])),
                          "qere": sorted({v["verseId"] for v in e.get("qereVariants") or []}),
                          "stems": dict(stems.most_common()), "stemVerses": {k: list(dict.fromkeys(v)) for k, v in by_stem.items()},
                          "langs": dict(langs), "genders": dict(genders), "pos": dict(pos.most_common(4)), "mainPos": entry_pos(e),
                          "confidence": e.get("definitionConfidence")}
    return out

def load_index():
    f = index_path()
    if not f.exists() or any(letter_path(l).stat().st_mtime > f.stat().st_mtime for l in LETTERS):
        return build_index()
    return read_json(f)

def verse_texts():
    f = BUILD / "verses.json"
    if f.exists():
        return read_json(f)
    out = defaultdict(list)
    for t in iter_tokens(paths(ROOT / "build")["tokens"]):
        out[t["verseId"]].append((t["tokenPosition"], consonants(t["form"]), t["tokenId"]))
    res = {v: " ".join(w for _, w, _ in sorted(ws)) for v, ws in out.items()}
    BUILD.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return res

# --------------------------------------------------------- condensing full BDB

FORMS = re.compile(r"^(—|;|:|,|\s)*(Pf\.|Impf\.|Imv\.|Inf\.|Pt\.|abs\.|cstr\.|sf\.|pl\.|du\.|sg\.|f\.|m\.|3 ms|only Pf|only Impf|only Pt|only Inf)", re.I)
COGNATE = re.compile(r"\((?=[^()]*\b(NH|Arabic|Aramaic|Assyrian|Syriac|Ethiopic|Sab\.|Ph\.|MI|Palm\.|Nab\.|Phoenician|Targum|Biblical Aramaic|Talmud|id\.)\b)(?:[^()]|\([^()]*\))*\)")
STEM_TAG = {"qal": "Qal", "niph": "Ni", "piel": "Pi", "pi": "Pi", "pual": "Pu", "pu": "Pu", "hiph": "Hi", "hoph": "Ho", "hithp": "Hith"}

def stem_tag(form):
    f = re.sub(r"[^A-Za-zʿōēāôêî]", "", str(form or ""))
    return STEM_TAG.get(f.lower(), f[:8])

def bdb_senses(rec):
    """[(tag, html)] with a tag unique within the record: B, B1a, BQal2, BPi5 ..."""
    out, seen = [], Counter()
    base = "BA" if rec["lang"] == "arc" else "B"
    def go(node, stem, path):
        for s in node.get("senses", []) or []:
            st = stem_tag(s["form"]) if s.get("form") else stem
            p = "" if s.get("form") and not s.get("num") else path
            num = re.sub(r"[^\w]", "", str(s.get("num") or ""))
            here = p + num
            if s.get("definition"):
                out.append((base + st + here, s["definition"]))
            go(s, st, here)
    go(rec["content"], "", "")
    return out

def condense(rec, own, cap, refs_per_sense=5, sense_cap=420):
    lines, total = [], 0
    for tag, html in bdb_senses(rec):
        hits = []
        def ref(v):
            if v in own and v not in hits: hits.append(v)
            return "¤"
        t = bdb_full.plain(html, ref)
        for _ in range(3):
            t = COGNATE.sub("", t)
        t = re.sub(r"(¤[\s,;:.]*)+(\+ ?\d+ times?)?", "… ", t)
        t = re.sub(r"\(\s*[JEDPHR]{1,2}\s*\)|\(…\s*\)", "", t)
        t = re.sub(r"\s+", " ", t).strip(" ;,…")
        if FORMS.match(t):
            t = t[:60] + "…" if len(t) > 60 and not re.search(r"[a-z]{4,} [a-z]{3,}", t[60:]) else t[:sense_cap]
        elif len(t) > sense_cap:
            t = t[:sense_cap] + "…"
        if not t and not hits:
            continue
        shown = " ".join(hits[:refs_per_sense]) + (f" +{len(hits) - refs_per_sense}" if len(hits) > refs_per_sense else "")
        line = f"[{tag}] {t}" + (f" ‹{shown}›" if shown else "")
        total += len(line)
        if total > cap:
            lines.append(f"[cut at {cap} chars; the rest: python3 scripts/lexicon.py bdb KEY]"); break
        lines.append(line)
    return lines

# ----------------------------------------------------------------- dossiers

COMMENT_ORDER = ("Metzudat Zion", "Rashi", "Radak", "Ibn Ezra", "Metzudat David", "Ralbag", "Malbim", "Steinsaltz")

def commentary():
    out = {}
    for letter in LETTERS:
        f = ROOT / "build" / "research" / f"{letter}.jsonl"
        for line in f.open(encoding="utf-8") if f.exists() else ():
            r = json.loads(line)
            if r["commentary"]:
                out[f"{r['strongNumber']}|{r['lexiconEntryId']}"] = r["commentary"]
    return out

def dossier(key, x, ctx):
    recs, bmap, src, li, verses, comm, shared = (ctx[k] for k in ("recs", "map", "src", "li", "verses", "comm", "shared"))
    number, lex_id = key.split("|")
    own = set(x["verses"]) | set(x["qere"])
    strong = src.strong(number)
    head = f"## {key}|{x['headword']}|{x['mainPos']}|n={x['count']}"
    if x["stems"]:
        head += "|" + ",".join(f"{k} {v}" for k, v in x["stems"].items())
    g = {k: v for k, v in x["genders"].items() if k in "mf"}
    if g: head += "|" + "/".join(f"{k}{v}" for k, v in g.items())
    out = [head, "G: " + x["gloss"]]
    if strong: out.append("S: " + strong["plain"]["meaning"][:260])
    m = bmap.get(key, {"rids": [], "join": "none"})
    n = x["count"]
    cap = 900 if n <= 3 else 1600 if n <= 20 else 3000 if n <= 100 else 6500 if n <= 400 else 9000
    for rid in m["rids"][:2]:
        out.append(f"BDB {rid} {recs[rid]['headword']} ({m['join']}):")
        out += condense(recs[rid], own, cap, 4 if n <= 100 else 6, 420 if n > 20 else 330)
    if not m["rids"]:
        xml = src.bdb(lex_id)
        out.append("BDB (pinned XML only): " + (re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", xml["entryBodyXml"]))[:700] if xml else "none"))
    sib = [k for k in shared[consonants(x["headword"])] if k != key][:5]
    if sib:
        out.append("homographs: " + " ; ".join(f"{k} {ctx['index'][k]['headword']} = {ctx['index'][k]['gloss'][:45]}" for k in sib))
    if n <= 6:
        for v in x["verses"][:4 if n <= 6 else 2]:
            ws = verses.get(v, "")
            out.append(f"v {v}: " + clip(ws, x["headword"]))
    if n <= 3 and "Np" not in x["mainPos"]:
        cs = sorted(comm.get(key, []), key=lambda c: next((i for i, w in enumerate(COMMENT_ORDER) if c.startswith(w)), 9))
        out += ["c " + c[:200] for c in cs[:3]]
    return "\n".join(out)

def clip(text, headword, width=170):
    if len(text) <= width:
        return text
    stem = consonants(headword)[:3]
    i = max(text.find(stem), 0)
    a = max(0, i - width // 2)
    return ("…" if a else "") + text[a:a + width] + "…"

PRIORITY_WORDS = ["1288|bzi", "5769|jeh", "5315|ikq"]

def tier(key, x, shared):
    """The order of the task: frequent, polysemous, stems, homographs, never rechecked, rare, names, Aramaic, rest."""
    name, arc, n = "Np" in x["mainPos"], x["mainPos"].startswith("A:"), x["count"]
    if arc: return "7-aramaic"
    if name: return "6-names"
    if n >= 300: return "1-frequent"
    if n >= 60: return "2-common"
    if x["stems"] and len(x["stems"]) > 1: return "3-verbs"
    if len(shared[consonants(x["headword"])]) > 1 and n > 3: return "4-homographs"
    if n <= 3: return "8-rare"
    return "5-regular"

def context():
    index = load_index()
    p = paths(ROOT / "build")
    shared = defaultdict(list)
    for k, x in index.items():
        shared[consonants(x["headword"])].append(k)
    return {"index": index, "recs": bdb_full.load_records(), "map": read_json(bdb_full.OUT / "map.json"), "src": Sources(p["lexicon"]),
            "li": bdb_full.lexical_index(p["lexicon"]), "verses": verse_texts(), "comm": commentary(), "shared": shared}

def cmd_dossier(args):
    """Batches for every entry that has none yet (batches.json) and is not in the ledger: safe to run again."""
    ctx, ledger = context(), load_ledger()
    out, mf = BUILD / "batches", BUILD / "batches.json"
    out.mkdir(parents=True, exist_ok=True)
    manifest = read_json(mf) if mf.exists() else {}
    taken = {k for keys in manifest.values() for k in keys} | set(ledger)
    groups = defaultdict(list)
    for k, x in ctx["index"].items():
        t = tier(k, x, ctx["shared"])
        if k in taken or (args.tiers and t[0] not in args.tiers) or (args.joined and ctx["map"].get(k, {}).get("join") != "unique"):
            continue
        groups[t].append(k)
    limits = {"1-frequent": (10, 45000), "2-common": (22, 45000), "3-verbs": (40, 48000), "7-aramaic": (70, 48000)}
    total = made = 0
    for name in sorted(groups):
        keys = groups[name]
        if name in ("1-frequent", "2-common"):
            keys.sort(key=lambda k: -ctx["index"][k]["count"])
        max_n, max_c = limits.get(name, (75, 48000))
        i = 1 + max([int(b.rsplit("-", 1)[1]) for b in manifest if b.startswith(name + "-")] or [0])
        first, batch, size = i, [], 0
        def flush():
            nonlocal batch, size, i
            if batch:
                bid = f"{name}-{i:03d}"
                (out / f"{bid}.txt").write_text("\n\n".join(t for _, t in batch) + "\n", encoding="utf-8")
                manifest[bid] = [k for k, _ in batch]
                batch, size, i = [], 0, i + 1
        for k in keys:
            t = dossier(k, ctx["index"][k], ctx)
            if batch and (len(batch) >= max_n or size + len(t) > max_c):
                flush()
            batch.append((k, t)); size += len(t); total += len(t); made += 1
        flush()
        print(f"{name}: {len(keys)} entries, batches {first:03d}-{i - 1:03d}")
    write_json_if_changed(mf, manifest)
    print(f"{made} entries, {total:,} characters -> {out}; {len(taken) + made}/{len(ctx['index'])} entries batched")

# -------------------------------------------------------------------- parse

def parse_blocks(text, where=""):
    """-> ({key: block}, errors). A block keeps its lines in order; the parser never repairs anything."""
    blocks, errors, cur = {}, [], None
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        at = f"{where}:{n}"
        tag, _, rest = line.partition("|")
        if line.startswith("@"):
            parts = [x.strip() for x in line[1:].split("|")]
            if len(parts) != 3 or parts[2] not in VERDICTS:
                errors.append(f"{at}: bad header {line[:60]}"); cur = None; continue
            key = f"{parts[0]}|{parts[1]}"
            if key in blocks:
                errors.append(f"{at}: duplicate block {key}")
            cur = blocks[key] = {"verdict": parts[2], "gloss": None, "senses": [], "phrases": [], "notes": [], "related": [],
                                 "retired": [], "findings": []}
            continue
        if cur is None:
            errors.append(f"{at}: line outside a block"); continue
        f = [x.strip() for x in rest.split("|")]
        if tag == "G" and len(f) == 1 and f[0]: cur["gloss"] = f[0]
        elif tag == "S" and len(f) == 6 and f[0].isdigit():
            cur["senses"].append({"n": int(f[0]), "stem": None if f[1] in ("-", "") else f[1], "flags": f[2], "text": f[3],
                                  "refs": f[4].split(), "sources": f[5].split()})
        elif tag == "P" and len(f) == 3: cur["phrases"].append({"phrase": f[0], "meaning": f[1], "refs": f[2].split()})
        elif tag == "N" and f[0]: cur["notes"].append(" | ".join(f))
        elif tag == "R" and len(f) == 3: cur["related"].append({"key": f"{f[0]}|{f[1]}", "relation": f[2]})
        elif tag == "X" and len(f) == 2 and f[0].isdigit(): cur["retired"].append({"n": int(f[0]), "reason": f[1]})
        elif tag == "W" and len(f) >= 3: cur["findings"].append({"type": f[0], "severity": f[1], "what": " | ".join(f[2:])})
        else: errors.append(f"{at}: bad line {line[:70]}")
    return blocks, errors

_tags = {}
def bdb_tags(key):
    """Every sense tag a source field may cite for this entry (None = no full BDB record joined)."""
    if not _tags:
        recs = bdb_full.load_records()
        for k, m in read_json(bdb_full.OUT / "map.json").items():
            _tags[k] = {t for r in m["rids"] for t, _ in bdb_senses(recs[r])} | ({"B", "BA"} if m["rids"] else set())
    return _tags.get(key, set())

def check_block(key, b, index, bdb=True):
    x = index.get(key)
    if x is None:
        return [f"{key}: unknown entry"]
    errs, own = [], set(x["verses"]) | set(x["qere"])
    gloss = b["gloss"] or x["gloss"]
    limit = CONCISE_MAX_POLYSEMOUS if len(b["senses"]) >= 4 else CONCISE_MAX
    if b["verdict"] == "edit" and not b["gloss"]: errs.append("edit without a G line")
    if b["verdict"] == "ok" and b["gloss"] and b["gloss"] != x["gloss"]: errs.append("ok with a different G line")
    if b["verdict"] == "edit" and not b["findings"]: errs.append("edit without a W line")
    if b["gloss"]:
        if len(gloss) > limit: errs.append(f"gloss {len(gloss)} chars > {limit}")
        if not gloss.endswith("."): errs.append("gloss must end with a period")
        fake = {"definitionHe": gloss, "headword": x["headword"], "strongNumber": "0", "occurrences": []}
        errs += [f"gloss lint: {i}" for i in lint_entry(fake) if i not in ("over-160-chars", "repeats-headword")]
        if repeats_headword(gloss, x["headword"], is_name(x["mainPos"])): errs.append("gloss lint: repeats-headword")
        if "Np" in x["mainPos"] and len(re.findall(r"[א-ת]+", gloss)) < 3: errs.append("name without context")
    if not b["senses"]: errs.append("no senses")
    nums = [s["n"] for s in b["senses"]] + [r["n"] for r in b["retired"]]
    if len(nums) != len(set(nums)): errs.append("sense number used twice")
    for s in b["senses"]:
        w = f"S{s['n']}"
        if s["stem"] and s["stem"] not in x["stems"]: errs.append(f"{w}: stem {s['stem']} not attested ({','.join(x['stems']) or 'not a verb'})")
        if not s["flags"] or s["flags"][0] not in CERTAINTY or s["flags"][1:] not in ("", "f"): errs.append(f"{w}: flags {s['flags']!r}")
        if not s["text"] or (s["text"] == "=" and len(b["senses"]) > 1): errs.append(f"{w}: text")
        if s["text"] != "=" and repeats_headword(s["text"], x["headword"], is_name(x["mainPos"])): errs.append(f"{w}: repeats the headword")
        if not s["refs"]: errs.append(f"{w}: no verse")
        errs += [f"{w}: {r} is not a verse of this entry" for r in s["refs"] if r not in own]
        if s["stem"] and s["stem"] in x["stemVerses"]:
            errs += [f"{w}: {r} has no {s['stem']}" for r in s["refs"] if r in own and r not in x["stemVerses"][s["stem"]] and r not in x["qere"]]
        if not s["sources"]: errs.append(f"{w}: no source")
        for c in s["sources"]:
            if not SOURCE.match(c): errs.append(f"{w}: source {c!r}")
            elif bdb and c.startswith("B") and c not in bdb_tags(key):
                if not (c == "B" and not bdb_tags(key)): errs.append(f"{w}: no BDB sense {c}")
    for p in b["phrases"]:
        errs += [f"P {p['phrase']}: {r} is not a verse of this entry" for r in p["refs"] if r not in own]
        if not p["refs"]: errs.append(f"P {p['phrase']}: no verse")
    for r in b["related"]:
        if r["key"] not in index: errs.append(f"R: unknown entry {r['key']}")
    for f in b["findings"]:
        if f["type"] not in FINDINGS or f["severity"] not in SEVERITIES: errs.append(f"W: {f['type']}|{f['severity']}")
    return [f"{key} {x['headword']} {e}" for e in errs]

def cmd_check(args):
    index, bad, n = load_index(), 0, 0
    manifest = read_json(BUILD / "batches.json") if (BUILD / "batches.json").exists() else {}
    for f in map(Path, args.files):
        blocks, errs = parse_blocks(f.read_text(encoding="utf-8"), f.name)
        for k, b in blocks.items():
            errs += check_block(k, b, index)
        want = manifest.get(f.stem)
        if want:
            missing = [k for k in want if k not in blocks]
            errs += [f"missing block {k} {index[k]['headword']}" for k in missing]
            errs += [f"block outside this batch {k}" for k in blocks if k not in want]
        n += len(blocks); bad += len(errs)
        for e in errs[:args.max]:
            print("  " + e)
        if len(errs) > args.max: print(f"  … and {len(errs) - args.max} more")
        print(f"{f.name}: {len(blocks)}{'/' + str(len(want)) if want else ''} blocks, {len(errs)} errors")
    return 1 if bad else 0

# ----------------------------------------------------- collect, build, apply

LEDGER = ROOT / "reviews" / "lexicon-2" / "ledger.tsv"
SECOND = ROOT / "reviews" / "lexicon-2" / "second-review.txt"
BY, WHEN = "Claude (AI)", "2026-12-28"
HEADER = ("# {letter} — the extended lexicon (docs/LEXICON_FORMAT.md). Written and reviewed by Claude (AI); "
          "no entry is editorially approved.\n")

def render_block(key, b):
    out = [f"@{key}|{b['verdict']}"]
    if b["gloss"] and b["verdict"] != "ok": out.append("G|" + b["gloss"])
    out += [f"S|{s['n']}|{s['stem'] or '-'}|{s['flags']}|{s['text']}|{' '.join(s['refs'])}|{' '.join(s['sources'])}" for s in b["senses"]]
    out += [f"X|{r['n']}|{r['reason']}" for r in b["retired"]]
    out += [f"P|{x['phrase']}|{x['meaning']}|{' '.join(x['refs'])}" for x in b["phrases"]]
    out += [f"N|{n}" for n in b["notes"]]
    out += [f"R|{r['key']}|{r['relation']}" for r in b["related"]]
    out += [f"W|{w['type']}|{w['severity']}|{w['what']}" for w in b["findings"]]
    return "\n".join(out)

def load_lexicon_source(directory=SRC):
    blocks, errors = {}, []
    for letter in LETTERS:
        f = Path(directory) / f"{letter}.txt"
        if f.exists():
            got, errs = parse_blocks(f.read_text(encoding="utf-8"), f.name)
            blocks.update(got); errors += errs
    return blocks, errors

def write_lexicon_source(blocks, index):
    per = defaultdict(list)
    for k in index:            # the index keeps the order of the letter files
        if k in blocks:
            per[index[k]["letter"]].append(render_block(k, blocks[k]))
    for letter, items in per.items():
        write_text_if_changed(SRC / f"{letter}.txt", HEADER.format(letter=letter) + "\n" + "\n\n".join(items) + "\n")

def load_ledger():
    rows = {}
    if LEDGER.exists():
        for line in LEDGER.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#"):
                k, batch, verdict, old, second = (line.split("\t") + [""] * 5)[:5]
                rows[k] = {"batch": batch, "verdict": verdict, "old": old, "second": second}
    return rows

def write_ledger(rows, index):
    head = "# strong|lexId\tbatch\tfirst verdict\tconcise gloss before this round\tindependent second review\n"
    write_text_if_changed(LEDGER, head + "".join(
        f"{k}\t{r['batch']}\t{r['verdict']}\t{r['old']}\t{r['second']}\n" for k in index if (r := rows.get(k))))

def cmd_collect(args):
    """First-pass outputs -> data/lexicon + ledger. A block with any error is left out and reported, never repaired."""
    index = load_index()
    blocks, errs = load_lexicon_source()
    if errs: raise SystemExit("data/lexicon is malformed: " + "; ".join(errs[:3]))
    ledger, added, refused = load_ledger(), 0, []
    for f in sorted(map(Path, args.files)):
        got, errors = parse_blocks(f.read_text(encoding="utf-8"), f.name)
        refused += errors
        for k, b in got.items():
            e = check_block(k, b, index)
            if e: refused += e; continue
            if k in ledger and not args.replace: continue
            blocks[k] = b; added += 1
            ledger[k] = {"batch": f.stem, "verdict": b["verdict"], "old": ledger.get(k, {}).get("old") or index[k]["gloss"], "second": ""}
    write_lexicon_source(blocks, index); write_ledger(ledger, index)
    print(f"collected {added} new blocks; {len(blocks)}/{len(index)} entries in data/lexicon; refused {len(refused)}")
    for r in refused[:args.max]: print("  " + r)

def parse_second(text, where=""):
    """Second-review files: 'OK|strong|lexId[|note]' lines, and full replacement blocks that carry a V| line."""
    ok, replaced, notes, errors, chunk = {}, {}, {}, [], []
    def flush():
        nonlocal chunk
        if chunk:
            v = [l for l in chunk if l.startswith("V|")]
            got, errs = parse_blocks("\n".join(l for l in chunk if not l.startswith("V|")), where)
            errors.extend(errs)
            for k, b in got.items():
                if not v or len(v[0].split("|")) < 4: errors.append(f"{where}: {k} replaced without a V|type|severity|why line")
                else: replaced[k], notes[k] = b, v[0][2:]
            chunk = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"): continue
        if line.startswith("OK|"):
            flush(); p = line.split("|")
            if len(p) < 3: errors.append(f"{where}: {line}"); continue
            ok[f"{p[1]}|{p[2]}"] = "|".join(p[3:])
        else:
            if line.startswith("@"): flush()
            chunk.append(line)
    flush()
    return ok, replaced, notes, errors

def cmd_check2(args):
    index, bad = load_index(), 0
    manifest = read_json(BUILD / "batches2.json") if (BUILD / "batches2.json").exists() else {}
    for f in map(Path, args.files):
        ok, rep, _, errs = parse_second(f.read_text(encoding="utf-8"), f.name)
        for k, b in rep.items(): errs += check_block(k, b, index)
        want = manifest.get(f.stem, [])
        errs += [f"no verdict for {k} {index[k]['headword']}" for k in want if k not in ok and k not in rep]
        for e in errs[:args.max]: print("  " + e)
        print(f"{f.name}: ok {len(ok)}, replaced {len(rep)}, of {len(want)}; {len(errs)} errors"); bad += len(errs)
    return 1 if bad else 0

def cmd_collect2(args):
    index = load_index(); blocks, _ = load_lexicon_source(); ledger = load_ledger()
    kept = SECOND.read_text(encoding="utf-8").splitlines() if SECOND.exists() else [
        "# Independent second review (separate agents that did not write the entry). ok|strong|lexId|note  or  fix|strong|lexId|type|severity|why"]
    n_ok = n_fix = 0; refused = []
    for f in sorted(map(Path, args.files)):
        ok, rep, notes, errs = parse_second(f.read_text(encoding="utf-8"), f.name)
        refused += errs
        for k, note in ok.items():
            if k in ledger and not ledger[k]["second"]:
                ledger[k]["second"] = "ok"; kept.append(f"ok|{k}|{note}"); n_ok += 1
            elif args.again: kept.append(f"again-ok|{k}|{note}"); n_ok += 1
        for k, b in rep.items():
            e = check_block(k, b, index)
            if e: refused += e; continue
            if k in ledger and (args.again or not ledger[k]["second"]):
                old, again = blocks.get(k), "again-" if ledger[k]["second"] else ""
                if old and not b["findings"]: b["findings"] = old["findings"]
                blocks[k] = b; ledger[k]["second"] = "fixed"; kept.append(f"{again}fix|{k}|{notes[k]}"); n_fix += 1
    write_lexicon_source(blocks, index); write_ledger(ledger, index); write_text_if_changed(SECOND, "\n".join(kept) + "\n")
    print(f"second review: ok {n_ok}, fixed {n_fix}; refused {len(refused)}")
    for r in refused[:args.max]: print("  " + r)

UNSURE = re.compile("כנראה|אולי|ויש|יש המפרשים|לפי|ייתכן|אינה ודאית|אינו ודאי|מסופק|שנוי|סתומ| או |ואפשר|קרי")

def flags(k, block, x, old):
    """Mechanical signs of a defect that a reviewer must settle: a stem without a sense, a source's name inside the gloss, a misleading stem name."""
    out, gloss = [], block["gloss"] or old
    have = {s["stem"] for s in block["senses"]}
    if x["stems"] and not have & {None, "", "-"}:
        miss = {st: n for st, n in x["stems"].items() if st not in have}
        if miss: out.append("stems with occurrences and no sense line: " + ", ".join(f"{st} {n}" for st, n in miss.items())
                             + " (a passive or reflexive that follows wholly from a listed sense may stay without a line)")
    if re.search(r"Strong|BDB|סטרונג", gloss): out.append("the concise gloss names a dictionary (Strong/BDB); app readers do not know it: say what is doubtful in plain Hebrew, the source goes to S/N")
    by_verse = defaultdict(list)
    for s in block["senses"]:
        for r in s["refs"]: by_verse[r].append(s["flags"][0])
    if x["count"] <= 3 and not UNSURE.search(gloss) and any(len(f) > 1 and "d" in f for f in by_verse.values()):
        out.append("a rare word whose S lines give rival readings of the same verse, but the concise gloss states one of them as certain: "
                   "name the other in G too when a known commentator or BDB holds it, or say in the OK note why it is marginal")
    if "Ng" in x["mainPos"] and re.search("בשם זה|בשם הזה|על שם|ההיא", gloss):
        out.append("a name of origin that does not name the town, people or ancestor: write it (now allowed: \"בן העיר ערוער\")")
    return out

def cmd_dossier2(args):
    """Second-review batches: every entry whose gloss or verdict changed, plus a fixed sample of the 'ok' ones."""
    import hashlib
    ctx, ledger = context(), load_ledger(); blocks, _ = load_lexicon_source()
    out, mf = BUILD / "batches2", BUILD / "batches2.json"
    out.mkdir(parents=True, exist_ok=True)
    manifest = read_json(mf) if mf.exists() else {}
    taken = {k for ks in manifest.values() for k in ks}
    rf = BUILD / "rejoined.json"; rejoined = set(read_json(rf)) if rf.exists() else set()   # BDB join corrected after round one
    def sampled(k): return int(hashlib.sha1(k.encode()).hexdigest()[:8], 16) % 100 < args.sample
    todo = [k for k in ctx["index"] if k in blocks and k not in taken and not ledger[k]["second"]
            and (blocks[k]["verdict"] != "ok" or sampled(k) or k in rejoined or flags(k, blocks[k], ctx["index"][k], ledger[k]["old"]))]
    if args.flagged: todo = [k for k in ctx["index"] if ledger[k]["second"]      # a stem without a line was settled in the second review
                               and any(not f.startswith("stems ") for f in flags(k, blocks[k], ctx["index"][k], ledger[k]["old"]))]
    if args.tiers: todo = [k for k in todo if tier(k, ctx["index"][k], ctx["shared"])[0] in args.tiers]
    todo.sort(key=lambda k: (tier(k, ctx["index"][k], ctx["shared"]), -ctx["index"][k]["count"]))
    i = 1 + max([int(b.split("-")[1]) for b in manifest] or [0]); batch, size, first = [], 0, i
    def flush():
        nonlocal batch, size, i
        if batch:
            (out / f"second-{i:03d}.txt").write_text("\n\n".join(t for _, t in batch) + "\n", encoding="utf-8")
            manifest[f"second-{i:03d}"] = [k for k, _ in batch]; batch, size, i = [], 0, i + 1
    for k in todo:
        x = ctx["index"][k]
        d = dossier(k, dict(x, gloss=ledger[k]["old"]), ctx)
        d = d.replace("\nG: ", "\nOLD: ", 1)
        if len(d) > args.cap: d = d[:args.cap] + f"\n[cut; the rest: python3 scripts/lexicon.py bdb \"{k}\"]"
        fl = flags(k, blocks[k], x, ledger[k]["old"])
        t = d + "\n--- entry under review ---\n" + "".join(f"FLAG: {f}\n" for f in fl) + render_block(k, blocks[k])
        if batch and (len(batch) >= 60 or size + len(t) > 50000): flush()
        batch.append((k, t)); size += len(t)
    flush(); write_json_if_changed(mf, manifest)
    print(f"{len(todo)} entries, batches {first:03d}-{i - 1:03d}")

def cmd_report(args):
    from datetime import datetime
    ctx = build_context(); index, ledger = ctx["index"], ctx["ledger"]; blocks, _ = load_lexicon_source()
    T = lambda rows: "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in [rows[0], ["---"] * len(rows[0])] + rows[1:])
    names = {"1-frequent": "שכיחות מאוד (300+)", "2-common": "נפוצות (60–299)", "3-verbs": "פעלים בכמה בניינים", "4-homographs": "הומוגרפים",
             "5-regular": "רגילות", "6-names": "שמות", "7-aramaic": "ארמית", "8-rare": "נדירות ויחידאיות"}
    groups = defaultdict(list)
    for k, x in index.items(): groups[tier(k, x, ctx["shared"])].append(k)
    changed = [k for k in blocks if blocks[k]["gloss"] and blocks[k]["gloss"] != ledger.get(k, {}).get("old")]
    done = lambda ks: [k for k in ks if k in blocks]
    n_s = lambda ks: sum(len(blocks[k]["senses"]) for k in ks)
    rows = [["קבוצה", "ערכים", "נבדקו", "פירוש תמציתי שונה", "משמעות לא ידועה", "משמעויות מתועדות", "נבדקו שוב", "תוקנו בבדיקה השנייה"]]
    for g in sorted(groups):
        ks = done(groups[g])
        rows.append([names[g], len(groups[g]), len(ks), sum(k in set(changed) for k in ks), sum(blocks[k]["verdict"] == "uncertain" for k in ks), n_s(ks),
                     sum(bool(ledger[k]["second"]) for k in ks), sum(ledger[k]["second"] == "fixed" for k in ks)])
    rows.append(["**סך הכול**"] + [f"**{sum(r[i] for r in rows[1:]):,}**" for i in range(1, 8)])
    kinds = {"wrong": "שגוי", "missing-sense": "חסרה משמעות", "vague": "מעורפל או כללי מדי", "circular": "מעגלי", "modern": "משמעות מודרנית",
             "unsupported": "טענה בלי מקור", "missing-doubt": "ספק שלא צוין", "unclear": "לא ברור לקורא", "grammar": "דקדוק", "other": "אחר"}
    f = Counter((w["type"], w["severity"]) for b in blocks.values() for w in b["findings"])
    ftab = [["סוג הליקוי", "קריטי", "מהותי", "קל", "סך הכול"]] + [[he] + [f[(t, s)] for s in SEVERITIES] + [sum(f[(t, s)] for s in SEVERITIES)] for t, he in kinds.items()]
    ftab.append(["**סך הכול**"] + [f"**{sum(r[i] for r in ftab[1:])}**" for i in range(1, 5)])
    crit = sorted((k for k in changed if any(w["severity"] == "critical" for w in blocks[k]["findings"])), key=lambda k: -index[k]["count"])
    ex = [["ערך", "היקרויות", "לפני", "אחרי", "מה היה פגום"]] + [[index[k]["headword"], index[k]["count"], ledger[k]["old"], blocks[k]["gloss"],
          "; ".join(w["what"] for w in blocks[k]["findings"])[:260]] for k in crit[:args.examples]]
    dis = Counter(CERTAINTY[s["flags"][0]] for b in blocks.values() for s in b["senses"])
    text = f"""# התקדמות הביקורת המילונית (סבב 2)

נוצר על ידי `python3 scripts/lexicon.py report` ({datetime.now():%d.%m.%Y %H:%M}). אין לערוך ידנית.

> כל המספרים כאן מתארים ביקורת של Claude (AI). אף עורך אנושי לא בדק ערכים, אף ערך אינו `editoriallyApproved`, ואין כאן מדידת דיוק אנושית.

{T(rows)}

ודאות המשמעויות: בטוחה {dis['certain']:,}, סבירה {dis['probable']:,}, שנויה במחלוקת {dis['disputed']:,}. צירופים: {sum(len(b['phrases']) for b in blocks.values()):,}. הערות על ספק או מחלוקת: {sum(len(b['notes']) for b in blocks.values()):,}.

## ליקויים שנמצאו בפירושים הקודמים
{T(ftab)}

## דוגמאות: תיקונים קריטיים, מהשכיח לנדיר
{T(ex)}

הרשימה המלאה: `reviews/lexicon-2/ledger.tsv` (כל ערך, הפירוש הקודם וההכרעות) ושורות `W|` ב-`data/lexicon/<אות>.txt`.
"""
    write_text_if_changed(ROOT / "docs" / "LEXICON_PROGRESS.md", text)
    print("\n".join(" ".join(str(c) for c in r) for r in rows)); print(f"critical {len(crit)}, changed glosses {len(changed)}")

ISSUE_POS = {"N": "noun", "V": "verb", "A": "adjective", "R": "preposition", "D": "adverb", "C": "conjunction", "P": "pronoun",
             "T": "particle", "S": "suffix"}

def part_of_speech(x):
    code = x["mainPos"].removeprefix("A:")
    if code.startswith("Np"): return "proper-name"
    if code.startswith("Ng"): return "gentilic"
    if code.startswith("Ac"): return "cardinal-number"
    if code.startswith("Ao"): return "ordinal-number"
    return ISSUE_POS.get(code[:1], "unknown")

def gender_of(x):
    g = {k: v for k, v in x["genders"].items() if k in "mf"}
    b = x["genders"].get("b", 0) + x["genders"].get("c", 0)
    if part_of_speech(x) != "noun" or not (g or b): return None
    if b or (len(g) == 2 and min(g.values()) * 10 >= sum(g.values())): return "common"
    return {"m": "masculine", "f": "feminine"}[max(g, key=g.get)]

def root_of(lex_id, li):
    d = li.get(lex_id) or {}
    if d.get("etymType") == "main" and d.get("root"): return d["root"]
    parent = li.get(re.split(r"[,\s]+", d.get("etym") or "")[0]) if d.get("etymType") == "sub" else None
    return (parent or {}).get("root") or None

MAP_COPY = SRC / "bdb-map.json"

def load_map():
    """The join to the full BDB: build/bdb-full/map.json when present, else the committed compact copy."""
    f = bdb_full.OUT / "map.json"
    if f.exists(): return read_json(f)
    return {k: {"join": v[0], "rids": v[1:]} for k, v in read_json(MAP_COPY)["entries"].items()}

def sense_id(key, n):
    number, lex_id = key.split("|")
    return f"H{number}-{lex_id}.{n}"

def compile_entry(key, b, x, ctx):
    number, lex_id = key.split("|")
    m = ctx["map"].get(key, {"rids": [], "join": "none"})
    gloss = b["gloss"] or x["gloss"]
    root = root_of(lex_id, ctx["li"])
    row = ctx["ledger"].get(key, {})
    out = {"strongNumber": number, "lexiconEntryId": lex_id, "headword": x["headword"],
           "language": "aramaic" if x["langs"].get("A", 0) > x["langs"].get("H", 0) else "hebrew",
           "partOfSpeech": part_of_speech(x), "gender": gender_of(x),
           "root": {"value": root, "source": "HebrewLexicon LexicalIndex etym", "status": "source-asserted"} if root else None,
           "stems": x["stems"], "concise": gloss,
           "senses": [{"id": sense_id(key, s["n"]), "stem": s["stem"], "certainty": CERTAINTY[s["flags"][0]], "figurative": "f" in s["flags"][1:],
                       "text": gloss if s["text"] == "=" else s["text"], "verses": s["refs"], "sources": s["sources"]} for s in b["senses"]],
           "retiredSenses": [{"id": sense_id(key, r["n"]), "reason": r["reason"]} for r in b["retired"]],
           "phrases": b["phrases"], "notes": b["notes"],
           "related": [{"strongNumber": r["key"].split("|")[0], "lexiconEntryId": r["key"].split("|")[1], "relation": r["relation"]} for r in b["related"]],
           "homographs": [k for k in ctx["shared"][consonants(x["headword"])] if k != key],
           "bdb": {"records": m["rids"], "join": m["join"]},
           "review": {"round": 2, "verdict": b["verdict"], "by": BY, "at": WHEN, "secondReview": row.get("second") or None,
                      "findings": b["findings"], "editoriallyApproved": False}}
    return out

def build_context():
    index = load_index(); shared = defaultdict(list)
    for k, x in index.items(): shared[consonants(x["headword"])].append(k)
    return {"index": index, "shared": shared, "map": load_map(), "ledger": load_ledger(),
            "li": bdb_full.lexical_index(paths(ROOT / "build")["lexicon"])}

def cmd_build(args):
    ctx = build_context(); blocks, errors = load_lexicon_source()
    for k, b in blocks.items(): errors += check_block(k, b, ctx["index"])
    if errors:
        for e in errors[:20]: print("  " + e)
        raise SystemExit(f"{len(errors)} errors; nothing built")
    per = defaultdict(list)
    for k, x in ctx["index"].items():
        if k in blocks: per[x["letter"]].append(compile_entry(k, blocks[k], x, ctx))
    n = 0
    for letter in LETTERS:
        doc = {"format": "bible-concordance-lexicon/1", "letter": letter, "editoriallyApproved": False,
               "authorship": "Written and reviewed by Claude (AI) at the project owner's request; not reviewed by a human editor.",
               "entryCount": len(per[letter]), "entries": per[letter]}
        n += write_json_if_changed(SRC / "json" / f"{letter}.json", doc)
    ids = SRC / "sense-ids.txt"
    known = ids.read_text(encoding="utf-8").split() if ids.exists() else []
    fresh = [sense_id(k, s["n"]) for k in ctx["index"] if k in blocks for s in blocks[k]["senses"]]
    write_text_if_changed(ids, "\n".join(known + sorted(set(fresh) - set(known))) + "\n")      # append-only
    rows = ",\n".join(f"{json.dumps(k)}: {json.dumps([m['join'], *m['rids']], ensure_ascii=False)}" for k, m in ctx["map"].items())
    write_text_if_changed(MAP_COPY, '{"about": "entry -> [join, BDB record ids on Sefaria]; made by scripts/bdb_full.py map", "entries": {\n' + rows + "\n}}\n")
    print(f"built {sum(map(len, per.values()))}/{len(ctx['index'])} entries, {sum(len(b['senses']) for b in blocks.values())} senses; {n} files changed")

def cmd_apply(args):
    """Changed concise glosses -> data/drafts + data/alphabet, as a labelled Claude decision. Occurrences are asserted unchanged."""
    from scripts.concordance import letter_status, letter_summary, mark_ai_decided, update_draft_line
    blocks, _ = load_lexicon_source(); index = load_index(); total = Counter()
    for letter in LETTERS:
        todo = {k: b for k, b in blocks.items() if index[k]["letter"] == letter and b["gloss"] and b["gloss"] != index[k]["gloss"]}
        if not todo: continue
        d = read_json(letter_path(letter))
        before = json.dumps([e["occurrences"] for e in d["entries"]], ensure_ascii=False)
        for e in d["entries"]:
            b = todo.get(key_of(e))
            if not b: continue
            if (e.get("definitionVerification") or {}).get("editoriallyApproved"):
                total["humanApprovedKept"] += 1; continue
            e["definitionHe"] = b["gloss"]
            e["definitionConfidence"] = "uncertain" if b["verdict"] == "uncertain" or any(h in b["gloss"] for h in HEDGES) else "source-based"
            cited = list(dict.fromkeys(c for s in b["senses"] for c in s["sources"]))
            mark_ai_decided(e, {"decision": "edit", "by": BY, "at": WHEN, "requestedBy": "project owner", "round": 2,
                                "sources": "BDB 1906 full text, Strong, occurrences: " + " ".join(cited[:12]),
                                "replaced": "; ".join(w["what"] for w in b["findings"])[:400] or "wording"})
            update_draft_line(ROOT / "data" / "drafts" / f"{letter}.txt", (e["strongNumber"], e["lexiconEntryId"]), b["gloss"])
            total["edited"] += 1
        assert json.dumps([e["occurrences"] for e in d["entries"]], ensure_ascii=False) == before
        d["summary"] = letter_summary(d["entries"]); d["status"] = letter_status(d["summary"])
        write_json_if_changed(letter_path(letter), d)
    print(dict(total)); build_index()

# ------------------------------------------------------------------- lookup

def find_key(index, key):
    if key in index: return key
    hits = [k for k in index if k.split("|")[0] == key.split("|")[0]] or [k for k, x in index.items() if consonants(x["headword"]) == consonants(key)]
    if len(hits) == 1: return hits[0]
    raise SystemExit("one of: " + ", ".join(f"{k} {index[k]['headword']}" for k in hits) if hits else f"no entry {key}")

def cmd_bdb(args):
    index = load_index(); k = find_key(index, args.key); recs = bdb_full.load_records()
    for rid in read_json(bdb_full.OUT / "map.json").get(k, {}).get("rids", []):
        print(f"{rid} {recs[rid]['headword']}  https://www.sefaria.org/BDB,_{recs[rid]['headword'].replace(' ', '_')}")
        for tag, html in bdb_senses(recs[rid]):
            print(f"[{tag}] {bdb_full.plain(html)}")

def cmd_occ(args):
    index = load_index(); k = find_key(index, args.key); x = index[k]; v = verse_texts()
    refs = x["stemVerses"].get(args.stem, []) if args.stem else x["verses"]
    refs = [r for r in refs if not args.book or r.startswith(args.book + ".")]
    print(f"{k} {x['headword']}: {len(refs)} verses" + (f" ({args.stem})" if args.stem else ""))
    for r in refs[args.skip:args.skip + args.max]:
        print(f"{r}: {clip(v.get(r, ''), x['headword'], args.width)}")

def cmd_verse(args):
    v = verse_texts()
    for r in args.refs:
        print(f"{r}: {v.get(r, 'no such verse')}")

def normal_gloss(g, aramaic):
    """One way to write the stem names that unpointed Hebrew makes ambiguous ("בפועל" alone reads as "in practice"), and no
    ";" inside brackets: the app and the site show the text up to the first ";" alone."""
    def bracket(m):
        head, *rest = m.group(0).split("; ")
        return " ".join([head] + [("" if re.match("ו[א-ת]{2}", r) else "ו" if re.match("[א-ת]{3}", r) else "וכן ") + r for r in rest])
    if g.split(";")[0].count("(") != g.split(";")[0].count(")"): g = re.sub(r"\([^()]*\)", bracket, g)
    g = re.sub(r"(?<![א-ת])(ו?)בפועל(?: סביל)?(?= גם |\s*[:,]| ב[א-ת]+ [א-ת]{1,2}[״׳])", r"\1בבניין פועל", g)
    return re.sub(r"(?<![א-ת])(ו?)בהפעיל(?![א-ת])", r"\1בהפעל", g) if aramaic else g

def cmd_normalise(args):
    index, ledger = load_index(), load_ledger(); blocks, _ = load_lexicon_source(); n = 0
    for k, b in blocks.items():
        for old, right in (("מצודות ציון", "מצודת ציון"), ("מצודות דוד", "מצודת דוד")):
            b["notes"] = [t.replace(old, right) for t in b["notes"]]
        now = b["gloss"] or ledger[k]["old"]; new = normal_gloss(now, "A" in index[k]["langs"])
        if new == now: continue
        print(f"{k} {index[k]['headword']}: {new}"); n += 1
        if args.dry: continue
        if not b["gloss"] or b["gloss"] == ledger[k]["old"]:
            b["findings"].append({"type": "unclear", "severity": "minor", "what": "נקודה־פסיק בתוך הסוגריים קטעה את המשפט הראשון"
                                  if now.count(";") > new.count(";") else "שם הבניין נכתב כך שאפשר לטעות בו"})
            if b["verdict"] == "ok": b["verdict"] = "edit"
        b["gloss"] = new
        e = check_block(k, b, index)
        if e: print("  " + "; ".join(e))
    if not args.dry: write_lexicon_source(blocks, index); write_ledger(ledger, index)
    print(n)

def cmd_comm(args):
    """What the commentators say on a verse (Sefaria, cached under build/sefaria); --word keeps the part around a word."""
    import urllib.parse
    from scripts import sefaria_research as S
    for r in args.refs:
        links = S.get(S.API + "links/" + urllib.parse.quote(S.sefaria_ref(r).replace(" ", "_")) + "?with_text=1")
        if not isinstance(links, list): print(f"{r}: not available (the request failed)"); continue
        print(f"== {r}: {verse_texts().get(r, '')}")
        for l in links:
            who = (l.get("collectiveTitle") or {}).get("en", "")
            if l.get("category") not in ("Commentary", "Targum") or (who not in S.COMMENTATORS and "Onkelos" not in who and "Targum" not in who): continue
            text = S.plain(S.flat(l.get("he")))
            if not text: continue
            i = S.unpointed(text).find(S.unpointed(args.word)) if args.word else -1
            if args.word and i < 0 and len(text) > args.width: continue
            print(f"{who}: {text[max(0, i - args.width // 3):max(0, i) + args.width]}")

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("index").set_defaults(fn=lambda a: print(len(build_index())))
    c = sub.add_parser("dossier"); c.add_argument("--tiers", help="tier digits, e.g. 12"); c.add_argument("--joined", action="store_true")
    c.set_defaults(fn=cmd_dossier)
    c = sub.add_parser("check"); c.add_argument("files", nargs="+"); c.add_argument("--max", type=int, default=25); c.set_defaults(fn=cmd_check)
    for name, fn in (("collect", cmd_collect), ("check2", cmd_check2), ("collect2", cmd_collect2)):
        c = sub.add_parser(name); c.add_argument("files", nargs="+"); c.add_argument("--max", type=int, default=25)
        c.add_argument("--replace", action="store_true"); c.add_argument("--again", action="store_true", help="collect2: also entries already reviewed twice"); c.set_defaults(fn=fn)
    c = sub.add_parser("dossier2"); c.add_argument("--flagged", action="store_true", help="a third look at entries with a mechanical finding"); c.add_argument("--tiers", help="tier digits, e.g. 1234"); c.add_argument("--sample", type=int, default=12, help="percent of the ok entries"); c.add_argument("--cap", type=int, default=5200)
    c.set_defaults(fn=cmd_dossier2)
    c = sub.add_parser("report"); c.add_argument("--examples", type=int, default=25); c.set_defaults(fn=cmd_report)
    sub.add_parser("build").set_defaults(fn=cmd_build)
    sub.add_parser("apply").set_defaults(fn=cmd_apply)
    c = sub.add_parser("bdb"); c.add_argument("key"); c.set_defaults(fn=cmd_bdb)
    c = sub.add_parser("occ"); c.add_argument("key"); c.add_argument("--stem"); c.add_argument("--book"); c.add_argument("--max", type=int, default=30)
    c.add_argument("--skip", type=int, default=0); c.add_argument("--width", type=int, default=140); c.set_defaults(fn=cmd_occ)
    c = sub.add_parser("verse"); c.add_argument("refs", nargs="+"); c.set_defaults(fn=cmd_verse)
    c = sub.add_parser("normalise"); c.add_argument("--dry", action="store_true"); c.set_defaults(fn=cmd_normalise)
    c = sub.add_parser("comm"); c.add_argument("refs", nargs="+"); c.add_argument("--word"); c.add_argument("--width", type=int, default=420); c.set_defaults(fn=cmd_comm)
    a = ap.parse_args(argv)
    return a.fn(a) or 0

if __name__ == "__main__":
    sys.exit(main())
