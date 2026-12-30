#!/usr/bin/env python3
"""The complete Brown-Driver-Briggs (1906, public domain) as Sefaria serves it, joined to our entries.

Why: the pinned HebrewLexicon BDB XML is a work in progress. 6,395 of its entries are only "base"
(a gloss or two, no sense tree: עוֹלָם is three English words there, 34 KB in the full text), and the
first research pass (sefaria_research.py) kept only the "BDB Augmented Strong" abridgement. The full
"BDB Dictionary" / "BDB Aramaic Dictionary" records were downloaded and ignored.

  python3 scripts/bdb_full.py crawl     follow next/prev headwords until every reachable record is cached
                                        -> build/bdb-full/{he,arc}.jsonl (rid, headword, strong_numbers, html)
                                           build/bdb-full/failures.json   (what could not be read, never hidden)
  python3 scripts/bdb_full.py map       join records to concordance entries -> build/bdb-full/map.json
                                        (entry -> rids + the evidence for the join, or an explicit "none")

The pinned XML stays the source of the stored excerpts; this text is an additional, separately cited
source. Every request is cached under build/sefaria/ by URL.
"""
import argparse, concurrent.futures as cf, hashlib, json, re, sys, time, unicodedata, urllib.parse, urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.concordance import LETTERS, letter_path, paths, read_json, write_json_if_changed  # noqa: E402

CACHE = ROOT / "build" / "sefaria"
OUT = ROOT / "build" / "bdb-full"
WORDS = "https://www.sefaria.org/api/words/"
LEXICONS = {"BDB Dictionary": "he", "BDB Aramaic Dictionary": "arc"}
SUPERSCRIPT = str.maketrans("", "", "⁰¹²³⁴⁵⁶⁷⁸⁹ᴵⱽˣ")

def cache_file(url):
    return CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".json")

def get(url, tries=4):
    f = cache_file(url)
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; lexicon-research/1.0)"})
            with urllib.request.urlopen(req, timeout=40) as r:
                data = json.loads(r.read().decode("utf-8"))
            f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            time.sleep(0.1)
            return data
        except Exception as ex:   # noqa: BLE001 - reported to failures.json by the caller
            err = ex
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"{type(err).__name__}: {err}")

def clean(hw):
    return re.sub(r"\s+", " ", (hw or "").translate(SUPERSCRIPT)).strip()

def harvest(data, store):
    n = 0
    for e in data if isinstance(data, list) else []:
        lang = LEXICONS.get(e.get("parent_lexicon"))
        if lang and e.get("rid") and e["rid"] not in store[lang]:
            store[lang][e["rid"]] = {
                "rid": e["rid"], "lang": lang, "headword": e["headword"],
                "strong": [str(s) for s in e.get("strong_numbers") or []],
                "altHeadwords": e.get("alt_headwords") or [], "prev": e.get("prev_hw"), "next": e.get("next_hw"),
                "content": e.get("content") or {}}
            n += 1
    return n

TEXTS = "https://www.sefaria.org/api/texts/"
SPLIT = re.compile(r"(?=<strong>\s*(?:\d{1,2}|[a-m]|[IVX]{1,4})\s*\.?\s*</strong>|<strong>\s*(?:Qal|Niph|Pi|Pu|Hiph|Hoph|Hithp|Po|Pilp)[^<]{0,8}</strong>)")
MARK = re.compile(r"^<strong>\s*([^<]{1,10}?)\s*</strong>")
STEM_WORD = re.compile(r"^(Qal|Niph|Pi|Pu|Hiph|Hoph|Hithp|Po|Pilp)")

def text_record(lang, title, hw, data):
    """A record from the texts endpoint (one HTML string): split into the sense tree at BDB's bold numerals and stems."""
    html = " ".join(t for t in data["text"] if isinstance(t, str)) if isinstance(data.get("text"), list) else str(data.get("text") or "")
    if not html:
        return None
    senses, stem, num = [], None, None
    for part in SPLIT.split(html):
        m = MARK.match(part)
        if not part.strip():
            continue
        if not m:
            senses.append({"definition": part}); continue
        label, body = m.group(1).strip(), part[m.end():].strip()
        if STEM_WORD.match(label):
            stem = {"form": label, "senses": [{"definition": body}] if body else []}; num = None
            senses.append(stem)
        elif re.match(r"^[a-m]\.?$", label) and num is not None:
            num["senses"].append({"num": label, "senses": [{"definition": body}]})
        else:
            num = {"num": label, "senses": [{"definition": body}]}
            (stem["senses"] if stem else senses).append(num)
    strip = lambda r: r.split(", ", 1)[1] if r and ", " in r else None
    return {"rid": f"{title}:{hw}", "lang": lang, "headword": hw, "strong": [], "altHeadwords": [], "endpoint": "texts",
            "prev": strip(data.get("prev")), "next": strip(data.get("next")), "content": {"senses": senses}}

def crawl(args):
    store = {"he": {}, "arc": {}}
    titles = {"he": "BDB", "arc": "BDB Aramaic"}
    for f in CACHE.iterdir():
        if f.suffix != ".json":
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(d, list) and d and isinstance(d[0], dict) and "parent_lexicon" in d[0]:
            harvest(d, store)
    print(f"words endpoint, cached: he {len(store['he'])}, arc {len(store['arc'])}", flush=True)
    asked, failures = set(), {}
    for round_no in range(1, args.rounds + 1):
        known = {(l, r["headword"]) for l in store for r in store[l].values()}
        want = sorted({(l, h) for l in store for r in store[l].values() for h in (r["prev"], r["next"])
                       if h and (l, h) not in known} - asked)
        if not want:
            break
        def fetch(item):
            lang, h = item
            try:
                data = get(TEXTS + urllib.parse.quote(f"{titles[lang]}, {h}") + "?context=0")
            except RuntimeError as ex:
                return None, str(ex)
            rec = text_record(lang, titles[lang], h, data) if not data.get("error") else None
            return rec, None if rec else str(data.get("error") or "empty text")[:200]
        with cf.ThreadPoolExecutor(args.workers) as ex:
            for (lang, h), (rec, err) in zip(want, ex.map(fetch, want)):
                asked.add((lang, h))
                if rec: store[lang][rec["rid"]] = rec
                else: failures[f"{titles[lang]}, {h}"] = err
        print(f"round {round_no}: asked {len(want)}, he {len(store['he'])}, arc {len(store['arc'])}, failures {len(failures)}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for lang, recs in store.items():
        (OUT / f"{lang}.jsonl").write_text("".join(json.dumps(recs[r], ensure_ascii=False) + "\n" for r in sorted(recs)), encoding="utf-8")
    write_json_if_changed(OUT / "failures.json", failures)
    print(f"done: he {len(store['he'])}, arc {len(store['arc'])}, failures {len(failures)} -> {OUT}")

# --------------------------------------------------------------------- text

A_REF = re.compile(r'<a\b[^>]*\bdata-ref="([^"]*)"[^>]*>(.*?)</a>', re.S)
SEFARIA_BOOKS = {
    "Genesis": "Gen", "Exodus": "Exod", "Leviticus": "Lev", "Numbers": "Num", "Deuteronomy": "Deut", "Joshua": "Josh",
    "Judges": "Judg", "Ruth": "Ruth", "I Samuel": "1Sam", "II Samuel": "2Sam", "I Kings": "1Kgs", "II Kings": "2Kgs",
    "I Chronicles": "1Chr", "II Chronicles": "2Chr", "Ezra": "Ezra", "Nehemiah": "Neh", "Esther": "Esth", "Job": "Job",
    "Psalms": "Ps", "Proverbs": "Prov", "Ecclesiastes": "Eccl", "Song of Songs": "Song", "Isaiah": "Isa", "Jeremiah": "Jer",
    "Lamentations": "Lam", "Ezekiel": "Ezek", "Daniel": "Dan", "Hosea": "Hos", "Joel": "Joel", "Amos": "Amos",
    "Obadiah": "Obad", "Jonah": "Jonah", "Micah": "Mic", "Nahum": "Nah", "Habakkuk": "Hab", "Zephaniah": "Zeph",
    "Haggai": "Hag", "Zechariah": "Zech", "Malachi": "Mal"}

def verse_id(data_ref):
    m = re.match(r"(.+?) (\d+):(\d+)", data_ref or "")
    return f"{SEFARIA_BOOKS[m.group(1)]}.{m.group(2)}.{m.group(3)}" if m and m.group(1) in SEFARIA_BOOKS else None

def plain(html, ref=None):
    """HTML -> text; each verse link becomes ref(verseId) (default: the verse id itself)."""
    ref = ref or (lambda v: v)
    s = A_REF.sub(lambda m: ref(verse_id(m.group(1))) if verse_id(m.group(1)) else m.group(2), html or "")
    s = re.sub(r"<[^>]+>", "", s)
    for a, b in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&nbsp;", " "), ("&quot;", '"')):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()

def walk(content, depth=0, path=""):
    """Yield (depth, number path, form, html) for every definition in reading order."""
    for s in (content or {}).get("senses", []) or []:
        here = path + (s.get("num") or "")
        if s.get("definition"):
            yield depth, here, s.get("form") or "", s["definition"]
        yield from walk(s, depth + 1, here)

def record_text(rec):
    return " ".join(plain(h) for *_, h in walk(rec["content"]))

def load_records():
    out = {}
    for lang in ("he", "arc"):
        f = OUT / f"{lang}.jsonl"
        if not f.exists():
            raise SystemExit("run: python3 scripts/bdb_full.py crawl")
        for line in f.open(encoding="utf-8"):
            r = json.loads(line)
            out[r["rid"]] = r
    return out

# ---------------------------------------------------------------------- map

def cons(w):
    return "".join(c for c in unicodedata.normalize("NFD", w or "") if "א" <= c <= "ת")

def pointed(w):
    """Consonants + vowels + dagesh + shin/sin dots; no cantillation, meteg, brackets or superscripts."""
    return "".join(c for c in unicodedata.normalize("NFD", clean(w)) if "א" <= c <= "ת" or "\u05b0" <= c <= "\u05bc" or c in "\u05c1\u05c2\u05c7")

def cross_reference(text):
    t = re.sub(r"[\s\[\]א-ת\u0591-\u05c7.,;()IVX0-9]+", " ", text).strip()
    return len(text) < 110 and bool(re.match(r"^(textual error |i+ )*(v|see|=)\b", t))

STOP = {"the", "a", "of", "to", "be", "or", "and", "in", "is", "as", "for", "from", "with", "one", "name", "son", "prob"}

def words(s):
    return {w for w in re.findall(r"[a-z]{3,}", (s or "").lower()) if w not in STOP}

def lexical_index(lexicon_dir):
    """LexicalIndex.xml -> {lexId: {pos, def, root, etymType, bdb, twot, strong}}"""
    import xml.etree.ElementTree as ET
    local, out = (lambda t: t.rsplit("}", 1)[-1]), {}
    root = ET.parse(lexicon_dir / "LexicalIndex.xml").getroot()
    for part in (p for p in root.iter() if local(p.tag) == "part"):
        lang = part.get("{http://www.w3.org/XML/1998/namespace}lang") or ""
        for el in (x for x in part if local(x.tag) == "entry"):
            d = {"lang": lang, "pos": "", "def": "", "root": "", "etymType": "", "etym": "", "bdb": "", "twot": "", "strong": ""}
            for c in el:
                t = local(c.tag)
                if t == "w": d["headword"] = (c.text or "").strip()
                elif t in ("pos", "def"): d[t] = "".join(c.itertext()).strip()
                elif t == "etym":
                    d["root"], d["etymType"], d["etym"] = c.get("root") or "", c.get("type") or "", (c.text or "").strip()
                elif t == "xref":
                    d.update({k: c.get(k) or "" for k in ("bdb", "twot", "strong")})
            out[el.get("id")] = d
    return out

def bdb_xml_opening(sources, lex_id):
    b = sources.bdb(lex_id)
    if not b:
        return "", None
    text = re.sub(r"<[^>]+>", " ", b["entryBodyXml"])
    m = re.search(r"</w>\]?[^<\d]{0,12}(\d{1,4})\b", b["entryBodyXml"])
    return text, int(m.group(1)) if m else None

# Read by hand on 2026-12-28: BDB files these under another headword, so no automatic key finds them.
OVERRIDES = {"3240|fcw": ["BDB06150"],                          # יָנַח: BDB treats הִנִּיחַ under נוּחַ, Hiph. B
             "3187|faq": ["BDB:יַ֫חַשׂ", "BDB:יחשׂ"], "4394|gyw": ["BDB:מִלּוּא"], "599|axw": ["BDB:אָנֵף"],
             # the homonym that the Strong number of the record points at is a name (or the reverse)
             "203|aio": ["BDB:אוֹן²"], "420|ard": ["BDB:אֶלְדָּעָה"], "869|bim": ["BDB00974"], "1282|bzb": ["BDB01466"],
             "1293|bzm": ["BDB:בִּרָכָה"], "1300|bzs": ["BDB01492"], "1449|cga": ["BDB:גְּדֵרָה²"], "4088|gmo": ["BDB:מַדְמנָה"],
             "6388|kes": ["BDB:פֶּ֫לג"], "6569|kmb": ["BDB:פֶּ֫רֶש"], "7161|lne": ["BDB:קַרְנַ֫יִם"], "7529|mcz": ["BDB:רצף"],
             # the headword itself is a record of its own; the join had gone to a neighbour of the same root
             "2416|dub": ["BDB:חַיִּים"], "738|bdk": ["BDB:אַרְיֵה"], "741|bbm": ["BDB:אֲרִאֵיל"], "1266|byl": ["BDB:בְּרוֹת"],
             "640|azi": ["BDB:אָפַד"], "1664|cpe": ["BDB:גִּתָּ֑יִם"], "1858|cwk": ["BDB:דַּר²"], "1888|ogm": ["BDBA0230"],
             "1933|czm": ["BDB:הָוָא"], "371|apd": ["BDB:אִין"], "2678|efc": ["BDB:חֵ֫צִי"], "2712|egs": ["BDB:חֻקֹֿק"],
             "1754|fpb": ["BDB:כַּדּוּר"], "3733|fxu": ["BDB:כָּר"], "1688|gcu": ["BDB:לִדְבִר"], "227|gih": ["BDB:מֵאָז"],
             "4257|gtp": ["BDB:מַחֲלַת"], "4365|gxv": ["BDB04550"], "4880|hsl": ["BDB:מִשּׁוֹט"], "6595|kno": ["BDB:פָּתוֹת²"],
             "7754|mms": ["BDB09637"], "7933|mud": ["BDB:שֵׁ֫כֶן"], "4135|haz": ["BDB05471"],
             "4808|hpp": ["BDB09314", "BDB09315"], "2560|eaf": ["BDB:חמר²"], "7786|moi": ["BDB09826", "BDB09645"],
             # none of the cited verses is ours; [] = BDB has no record for this word, only for a homonym
             "541|avt": ["BDB:יָמַן"], "726|bcu": ["BDB00849"], "1274|byu": ["BDB01443", "BDB:בִּרְיָה"],
             "3249|fdf": ["BDB:סִרָה"], "3571|fql": ["BDB:כּוּשָׁי"], "3889|gen": ["BDB04930"], "4146|gox": ["BDB:מוֹסָד"],
             "4593|hgs": ["BDB:מָרַט"], "5683|jai": ["BDB06950"], "5887|jjc": ["BDB06427"], "6331|kcg": ["BDB08112"], "6887|krz": ["BDB08325"], "7738|mly": ["BDB:תְּשֻׁאָה"],
             "6288|kck": ["BDB07772"], "6679|kra": ["BDB08288"], "8009|mxc": ["BDB:שַׂלמוֹן"], "8284|nja": ["BDB10080"],
             "8565|nuk": ["BDB10915", "BDB10914"], "8599|nvx": ["BDB06427"], "6827|kyi": ["BDB08514"],
             "7465|mak": ["BDB09469"], "4077|oob": ["BDB Aramaic:מדיא"], "169|agw": [], "1180|bve": [], "1222|bwo": [],
             "1070|bqt": [], "6159|jut": [], "7497|mby": ["BDB09491"]}

# Records that BDB files under one noun or name although our entry is another part of speech, and it still cites its verses.
KEEP_JOIN = {"8076|mzv", "5917|jkn", "2661|eeg", "7955|paf"}

def cited_verses(rec):
    out = set()
    def go(node):
        for s in node.get("senses", []) or []:
            if s.get("definition"): plain(s["definition"], lambda v: (out.add(v), "")[1])
            go(s)
    go(rec["content"]); return out

def join_by_verses(out, entries, recs):
    """The strongest evidence there is: a record with the same consonants that cites the entry's own verses, at least twice
    as many as the record that Strong number, pointing and gloss had chosen, replaces it. -> number of joins changed."""
    same, cited, n = defaultdict(list), {}, 0
    for rid, r in recs.items():
        same[(r["lang"], cons(r["headword"]))].append(rid); cited[rid] = cited_verses(r)
    for e, arc in entries:
        key = f"{e['strongNumber']}|{e['lexiconEntryId']}"
        m, own = out[key], {o["verseId"] for o in e["occurrences"]}
        if m["join"] == "manual" or key in KEEP_JOIN: continue
        now = len(set().union(*(cited[r] for r in m["rids"])) & own) if m["rids"] else 0
        hits = sorted(((len(cited[r] & own), r) for r in same[("arc" if arc else "he", cons(e["headword"]))] if r not in m["rids"]), key=lambda t: (-t[0], t[1]))
        if hits and hits[0][0] > now and hits[0][0] >= 2 * now:
            best = [r for c, r in hits if c == hits[0][0]]
            out[key] = {"rids": best[:2], "join": "verses", "evidence": {r: [f"cites {hits[0][0]} of {len(own)} verses"] for r in best[:2]}}; n += 1
    return n

def cmd_map(args):
    from scripts.concordance import Sources, entry_pos
    p = paths(ROOT / "build")
    recs, sources, index = load_records(), Sources(p["lexicon"]), lexical_index(p["lexicon"])
    by_strong, by_cons, by_form = defaultdict(list), defaultdict(list), defaultdict(list)
    texts = {rid: record_text(r) for rid, r in recs.items()}
    for rid, r in recs.items():
        for s in r["strong"]:
            by_strong[(r["lang"], s)].append(rid)
        by_cons[(r["lang"], cons(r["headword"]))].append(rid)
        for w in {cons(w) for w in re.findall(r"[\u0590-\u05ea]+", " ".join([r["headword"], *(str(a.get("word", "") if isinstance(a, dict) else a) for a in r["altHeadwords"]), texts[rid][:260]]))}:
            if len(w) >= 2 and w != cons(r["headword"]):
                by_form[(r["lang"], w)].append(rid)     # headword printed in another form ("[שָׁמַי]", "שָׁמַ֫יִם")
    out, stats, seen = {}, Counter(), []
    # An entry that already has a review batch keeps its join: the reviewer cited sense tags of those records.
    mf, old = ROOT / "build" / "lexicon" / "batches.json", OUT / "map.json"
    frozen = {k for ks in read_json(mf).values() for k in ks} if mf.exists() and old.exists() else set()
    previous = read_json(old) if frozen else {}
    for letter in LETTERS:
        for e in read_json(letter_path(letter))["entries"]:
            key = f"{e['strongNumber']}|{e['lexiconEntryId']}"
            seen.append((e, entry_pos(e).startswith("A:")))
            if key in OVERRIDES and all(r in recs for r in OVERRIDES[key]):
                out[key] = {"rids": OVERRIDES[key], "join": "manual" if OVERRIDES[key] else "none"}; stats["manual"] += 1; continue
            if key in frozen and previous.get(key, {}).get("rids"):
                out[key] = previous[key]; stats["kept"] += 1; continue
            arc = entry_pos(e).startswith("A:")
            lang = "arc" if arc else "he"
            li = index.get(e["lexiconEntryId"], {})
            xml_text, xml_count = bdb_xml_opening(sources, e["lexiconEntryId"])
            want = words(li.get("def", "") + " " + xml_text)
            cands = {}
            pool = set(by_strong[(lang, e["strongNumber"])]) | set(by_cons[(lang, cons(e["headword"]))])
            if all(cross_reference(texts[r]) for r in pool):
                bare = cons(e["headword"].split(" ")[0] if " " in e["headword"] else e["headword"])
                pool |= set(by_form[(lang, cons(e["headword"]))]) | set(by_cons[(lang, bare)])
            for rid in pool:
                r, t, ev, score = recs[rid], texts[rid], [], 0
                if e["strongNumber"] in r["strong"]: score += 4; ev.append("strong")
                if pointed(r["headword"]) == pointed(e["headword"]): score += 4; ev.append("pointed")
                elif cons(r["headword"]) == cons(e["headword"]): score += 2; ev.append("consonants")
                elif rid in by_form[(lang, cons(e["headword"]))]: score += 3; ev.append("form in opening")
                m = re.match(r"\D{0,40}?(\d{1,4})\b", plain(next((h for *_, h in walk(r["content"])), "")))
                if xml_count and str(xml_count) in re.findall(r"\d+", " ".join(str(x) for x in (r["content"].get("occurrences"), m and m.group(1)))):
                    score += 2; ev.append("count")
                if want:
                    ov = len(want & words(t[:1500])) / len(want)
                    score += round(3 * ov, 1); ev.append(f"gloss {ov:.2f}")
                    if ov == 0 and "form in opening" in ev or ov == 0 and ev[0] == "strong" and len(ev) == 2:
                        continue        # another article that merely mentions the word
                if cross_reference(t): score -= 6; ev.append("cross-reference")
                if score >= 4: cands[rid] = (score, ev)
            ranked = sorted(cands.items(), key=lambda kv: (-kv[1][0], kv[0]))
            if not ranked:
                out[key] = {"rids": [], "join": "none"}; stats["none"] += 1; continue
            top = ranked[0][1][0]
            best = [r for r, (s, _) in ranked if s >= top - 0.5][:3]
            sure = top >= 7 or (top >= 5.5 and "pointed" in cands[best[0]][1])
            join = "ambiguous" if len(best) > 1 else "unique" if sure else "weak"
            stats[join] += 1
            out[key] = {"rids": best, "join": join, "evidence": {r: cands[r][1] for r in best}}
    stats["replaced by verses"] = join_by_verses(out, seen, recs)
    write_json_if_changed(OUT / "map.json", out)
    print(f"entries {len(out)}: " + ", ".join(f"{k} {v}" for k, v in stats.most_common()) + f" -> {OUT/'map.json'}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("crawl"); c.add_argument("--rounds", type=int, default=400); c.add_argument("--workers", type=int, default=4)
    c.set_defaults(fn=crawl)
    sub.add_parser("map").set_defaults(fn=cmd_map)
    a = ap.parse_args()
    a.fn(a)
