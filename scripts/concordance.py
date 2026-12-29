#!/usr/bin/env python3
"""One CLI for all 22 letters of the Hebrew Bible concordance.

Script-first, LLM-last: every bulk step (fetching pinned sources, importing
MorphHB, generating letters, auditing every occurrence, reporting status) is
deterministic and idempotent. Full results go to build/reports/*.json; the
terminal gets a short summary and the exceptions.

Sub-commands
  fetch-sources   shallow-fetch the pinned MorphHB and HebrewLexicon revisions
                  into build/sources/<name>-<rev>/ (skipped when complete)
  import          MorphHB wlc/*.xml -> build/tokens-<rev>.jsonl (+ qere sidecar),
                  then the independent verse/word-id audit
  generate        build letter files from the token stream and the lexicon,
                  preserving definition fields of existing entries;
                  --dry-run reports the delta without writing anything
  audit           compare every stored occurrence and every stored Strong/BDB
                  excerpt with the pinned sources, offline from the cache
  worksheet       build/worksheets/<letter>.tsv: one compact line per entry
                  (the only input the LLM reads to write Hebrew glosses)
  enrich          join data/drafts/<letter>.txt (strong|lexId|gloss) with the
                  Strong/BDB excerpts and fill the definition* fields
  lint            report glosses that are missing, repeat the headword, are too
                  long, or are proper names without context
  status          22-letter status table (markdown), optionally to a file
  validate        check every letter file and the manifest against schemas/*.json
                  plus the counts and unique ids (also run by audit --all)
  review-sheet    reviews/<letter>.md: one Markdown row per entry for the editor,
                  with an empty "הכרעה" column (docs/EDITORIAL_REVIEW.md)
  decisions-from-sheet  the filled "הכרעה" column -> reviews/<letter>-decisions.txt
  ai-decide       apply Claude's researched decisions (reviews/<letter>-ai-decisions.txt):
                  status "ai-decided", labelled as Claude's, never editoriallyApproved
  approve         apply reviews/<letter>-decisions.txt (strong|lexId|approve|edit|
                  reject|uncertain): the only command that sets editoriallyApproved
  build-site      data/alphabet -> <out>/<letter>/index.json (entries without
                  occurrences or XML excerpts) + one <strong>-<lexId>.json shard per
                  entry, the small files docs/index.html loads (pages.yml runs it)
  export-app      data/alphabet -> build/app/{entries.json,occurrences.bin}, the small
                  offline files the "הראשון בחידון" app ships, in the app text's own
                  coordinates (see docs/APP_EXPORT.md)
  export-app-lexicon  data/lexicon/json -> build/app/lexicon.json, the extended entries
                  for a future app version; not published, app/v1 is not touched
  publish-app     export-app, then app/v1/{entries.json,manifest.json} with the next
                  dataVersion: what the app downloads to update its definitions
                  without a release (pages.yml serves it)
  check-app-text  map every written MorphHB token onto the app's own Bible text
                  (allChapters/*.txt) and report what does not map 1:1

tokenPosition semantics (decision of 2026-11-22): 1-based index in the WRITTEN
token stream of the verse. Qere words inside <note> never take a position.
See docs/DATA_MODEL.md.
"""
import argparse
import json
import re
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import import_morphhb, audit_morphhb, app_export  # noqa: E402

LETTERS = "אבגדהוזחטיכלמנסעפצקרשת"
MORPHHB_REV = "db6c5c9b46b8f39346f10915ddb1a70dcd429901"
LEXICON_REV = "21c9add13bc727d3a951361778e97e3ff7afd1ce"
MORPHHB_URL = "https://github.com/openscriptures/morphhb.git"
LEXICON_URL = "https://github.com/openscriptures/HebrewLexicon.git"
LICENSE = "CC BY 4.0"
LEMMA_REF = re.compile(r"(\d+)\s?([a-z])?")
EXCEPTIONS_PATH = ROOT / "data" / "lexicon-exceptions.json"

# ----------------------------------------------------------------- helpers

def log(msg):
    print(msg, flush=True)

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def write_json_if_changed(path, obj):
    text = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    path = Path(path)
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True

def consonants(word):
    return "".join(ch for ch in unicodedata.normalize("NFD", word) if "א" <= ch <= "ת")

def strip_points(s):
    return re.sub(r"[֑-ׇ]", "", s)

def lemma_refs(raw):
    """MorphHB lemma -> list of (strongNumber, augKey).

    'c/5921 a' -> [('5921', '5921a')]; '1121' -> [('1121', '1121')];
    prefix-only lemmas such as 'l' or 'c' -> []."""
    if not raw:
        return []
    out = []
    for number, suffix in LEMMA_REF.findall(raw):
        number = str(int(number))
        out.append((number, number + (suffix or "")))
    return out

def paths(build):
    build = Path(build)
    return {
        "build": build,
        "morphhb": build / "sources" / f"morphhb-{MORPHHB_REV}",
        "lexicon": build / "sources" / f"hebrewlexicon-{LEXICON_REV}",
        "tokens": build / f"tokens-{MORPHHB_REV}.jsonl",
        "qere": build / f"qere-{MORPHHB_REV}.jsonl",
        "reports": build / "reports",
    }

# ----------------------------------------------------------- fetch-sources

def shallow_fetch(url, rev, dest):
    marker = dest / ".complete"
    if marker.exists() and marker.read_text().strip() == rev:
        log(f"cached   {dest.name}")
        return False
    dest.mkdir(parents=True, exist_ok=True)
    run = lambda *a: subprocess.run(["git", "-C", str(dest), *a], check=True, capture_output=True, text=True)
    if not (dest / ".git").exists():
        run("init", "-q")
        run("remote", "add", "origin", url)
    run("fetch", "-q", "--depth", "1", "origin", rev)
    run("checkout", "-q", "--detach", "FETCH_HEAD")
    head = run("rev-parse", "HEAD").stdout.strip()
    if head != rev:
        raise SystemExit(f"{dest}: checked out {head}, expected {rev}")
    marker.write_text(rev + "\n")
    log(f"fetched  {dest.name}")
    return True

def cmd_fetch_sources(args):
    p = paths(args.build)
    shallow_fetch(MORPHHB_URL, MORPHHB_REV, p["morphhb"])
    shallow_fetch(LEXICON_URL, LEXICON_REV, p["lexicon"])

# ------------------------------------------------------------------ import

def cmd_import(args):
    p = paths(args.build)
    wlc = p["morphhb"] / "wlc"
    if not wlc.is_dir():
        raise SystemExit("MorphHB cache missing; run fetch-sources first")
    if p["tokens"].exists() and not args.force:
        log(f"cached   {p['tokens'].name} ({sum(1 for _ in p['tokens'].open(encoding='utf-8'))} tokens)")
    else:
        import_morphhb.run(wlc, p["tokens"], MORPHHB_REV, qere_output=p["qere"])
    audit_morphhb.audit(wlc, p["tokens"])
    log("PASS independent verse/word-id audit of the token stream")

# ----------------------------------------------------------------- lexicon

def load_lexicon(directory):
    """LexicalIndex + AugIndex -> (entries{id: headword}, strong_index{num: {ids}},
    aug{key: id}, bdb_by_entry{id: bdbId})."""
    import xml.etree.ElementTree as ET
    local = lambda tag: tag.rsplit("}", 1)[-1]
    entries, bdb_by_entry, strong_index = {}, {}, defaultdict(set)
    for _, el in ET.iterparse(directory / "LexicalIndex.xml", events=("end",)):
        if local(el.tag) != "entry":
            continue
        entry_id = el.get("id")
        headword = next(("".join(w.itertext()).strip() for w in el if local(w.tag) == "w"), None)
        if entry_id and headword:
            entries[entry_id] = headword
            for xref in (x for x in el if local(x.tag) == "xref"):
                for strong in re.findall(r"\d+", xref.get("strong") or ""):
                    strong_index[str(int(strong))].add(entry_id)
                if xref.get("bdb"):
                    bdb_by_entry[entry_id] = xref.get("bdb")
        el.clear()
    aug = {}
    for _, el in ET.iterparse(directory / "AugIndex.xml", events=("end",)):
        if local(el.tag) == "w" and el.get("aug"):
            aug[el.get("aug")] = (el.text or "").strip()
        el.clear()
    for lex_id, (source, corrected) in headword_corrections().items():
        if lex_id not in entries: continue      # a partial lexicon (test fixture); audit reports an entry that the source lacks
        if entries[lex_id] != source:
            raise SystemExit(f"data/headword-corrections.tsv: {lex_id} is {entries[lex_id]!r} in the source, not {source!r}")
        entries[lex_id] = corrected
    return entries, strong_index, aug, bdb_by_entry

def headword_corrections(path=None):
    """Judged corrections of the pinned lexicon's dictionary forms -> {lexiconEntryId: (in the source, corrected)}."""
    path = Path(path or ROOT / "data" / "headword-corrections.tsv")
    rows = [l.split("\t") for l in path.read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")] if path.exists() else []
    return {r[0].split("|")[1]: (r[1], r[2]) for r in rows}

def resolve(aug_key, number, entries, strong_index, aug):
    """-> (lexiconEntryId, joinMethod) or (None, reason)."""
    for key, method in ((aug_key, "aug-index"), (number, "aug-index")):
        lex_id = aug.get(key)
        if lex_id in entries:
            return lex_id, method
    ids = strong_index.get(number, ())
    if len(ids) == 1:
        return next(iter(ids)), "unique-strong-fallback"
    return None, ("ambiguous-strong" if len(ids) > 1 else "unmapped-strong")

# ---------------------------------------------------------------- generate

def iter_tokens(path):
    with Path(path).open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                yield json.loads(line)

def qere_record(rec, matched):
    """The stored form of one Qere variant under one entry (the sidecar line minus its source block)."""
    return {"verseId": rec["verseId"], "variantOrdinal": rec["variantOrdinal"],
            "words": [{k: w.get(k) for k in ("tokenId", "form", "lemmaRaw", "morphRaw")} for w in rec["words"]],
            "matchedWords": matched, "ketivSpan": rec.get("ketivSpan", []), "ketivAlignment": rec.get("ketivAlignment")}

def qere_by_entry(qere_path, entries, strong_index, aug, stats):
    """Qere sidecar -> {(letter, strong, lexId): [variant records]} and the Qere lemmas no written entry carries."""
    out, orphans = defaultdict(list), []
    if not qere_path or not Path(qere_path).exists():
        return out, orphans
    for rec in iter_tokens(qere_path):
        stats["qereVariants"] += 1
        keys = defaultdict(list)
        for i, w in enumerate(rec["words"]):
            for number, aug_key in lemma_refs(w.get("lemmaRaw")):
                lex_id, _ = resolve(aug_key, number, entries, strong_index, aug)
                letter = consonants(entries[lex_id])[:1] if lex_id else ""
                if lex_id and letter in LETTERS:
                    if i not in keys[(letter, number, lex_id)]:
                        keys[(letter, number, lex_id)].append(i)
                else:
                    stats["qereRefsUnresolved"] += 1
        for key, matched in keys.items():
            out[key].append(qere_record(rec, matched))
            stats["qereRefsAssigned"] += 1
        if not keys:
            # Ketiv without Qere, or a Qere whose words carry no resolvable Strong lemma (e.g. the
            # prefix-only לו for לא): filed under the entry of the Ketiv word(s) it replaces.
            orphans.append(rec)
    return out, orphans

def generate_all(tokens_path, lexicon_dir, qere_path=None):
    """One pass over the token stream -> {letter: entries rows}, unresolved, stats.

    With qere_path, each row also gets qereVariants: the Qere readings (sidecar records) whose
    words carry this entry's lemma. Qere words never become occurrences and take no position."""
    entries, strong_index, aug, _ = load_lexicon(lexicon_dir)
    occurrences = defaultdict(list)
    unresolved = defaultdict(lambda: {"tokenCount": 0, "exampleVerse": None, "reason": None})
    stats = Counter()
    seen = set()
    for token in iter_tokens(tokens_path):
        if token["tokenId"] in seen:
            raise ValueError("Duplicate tokenId: " + token["tokenId"])
        seen.add(token["tokenId"])
        stats["tokens"] += 1
        refs = lemma_refs(token.get("lemmaRaw"))
        if not refs:
            stats["tokensWithoutStrong"] += 1
            continue
        for number, aug_key in sorted(refs, key=lambda r: int(r[0])):
            lex_id, method = resolve(aug_key, number, entries, strong_index, aug)
            if lex_id is None:
                row = unresolved[aug_key]
                row["tokenCount"] += 1
                row["exampleVerse"] = row["exampleVerse"] or token["verseId"]
                row["reason"] = method
                stats["unresolvedRefs"] += 1
                continue
            headword = entries[lex_id]
            letter = consonants(headword)[:1]
            if letter not in LETTERS:
                stats["headwordWithoutHebrewInitial"] += 1
                continue
            occurrences[(letter, number, lex_id, headword, method)].append({
                "tokenId": token["tokenId"], "verseId": token["verseId"],
                "tokenPosition": token["tokenPosition"], "form": token["form"],
                "readingType": token["readingType"], "lemmaRaw": token.get("lemmaRaw"),
                "morphRaw": token.get("morphRaw"), "source": token["source"]})
            stats["assignedRefs"] += 1
    qere, empty = qere_by_entry(qere_path, entries, strong_index, aug, stats)
    token_key = {t["tokenId"]: (k[0], k[1], k[2]) for k, toks in occurrences.items() for t in toks}
    written = set(token_key.values())
    for key in [k for k in qere if k not in written]:
        # Qere-only lemma: no written occurrence, so no entry of its own. Listed in unresolved.json
        # below, and also shown under the entry of the Ketiv word it replaces.
        for v in qere[key]:
            for k2 in dict.fromkeys(token_key[t] for t in v["ketivSpan"] if t in token_key):
                if not any(x["verseId"] == v["verseId"] and x["variantOrdinal"] == v["variantOrdinal"] for x in qere[k2]):
                    qere[k2].append(dict(v, matchedWords=[]))
                    stats["qereFiledUnderKetiv"] += 1
    if empty:
        for rec in empty:
            keys = list(dict.fromkeys(token_key[t] for t in rec.get("ketivSpan", []) if t in token_key))
            for key in keys:
                qere[key].append(qere_record(rec, []))
                stats["qereFiledUnderKetiv"] += 1
            if not keys:   # neither reading carries a Strong lemma (preposition + suffix on both sides)
                row = unresolved["qere:" + "/".join(w.get("lemmaRaw") or "-" for w in rec["words"])]
                row["tokenCount"] += 1
                row["exampleVerse"] = row["exampleVerse"] or rec["verseId"]
                row["reason"] = "qere reading and its ketiv carry no Strong lemma (prefix-only), so no entry"
                row.setdefault("qereVariants", []).append(f"{rec['verseId']}#{rec['variantOrdinal']}")
                stats["qereWithoutAnyEntry"] += 1
    by_letter = defaultdict(list)
    as_in_source = {lex_id: source for lex_id, (source, _) in headword_corrections().items()}   # a corrected form keeps its place in the order
    for (letter, number, lex_id, headword, method), toks in sorted(
            occurrences.items(), key=lambda kv: (kv[0][0], consonants(as_in_source.get(kv[0][2], kv[0][3])), int(kv[0][1]), kv[0][2])):
        by_letter[letter].append({"strongNumber": number, "lexiconEntryId": lex_id, "headword": headword,
                                  "joinMethod": method, "reviewStatus": "needs-human-review",
                                  "occurrenceCount": len(toks), "occurrences": toks})
        variants = qere.pop((letter, number, lex_id), None)
        if variants:
            by_letter[letter][-1]["qereVariants"] = variants
            stats["qereVariantsStored"] += len(variants)
    for (letter, number, lex_id), variants in sorted(qere.items()):
        stats["qereOnlyLemmas"] += 1
        stats["qereVariantsWithoutWrittenEntry"] += len(variants)
        unresolved["qere:" + number]["tokenCount"] += len(variants)
        unresolved["qere:" + number]["exampleVerse"] = variants[0]["verseId"]
        unresolved["qere:" + number]["qereVariants"] = [f"{v['verseId']}#{v['variantOrdinal']}" for v in variants]
        unresolved["qere:" + number]["reason"] = f"qere-only lemma {lex_id} ({letter}): no written occurrence, so no entry"
    return by_letter, dict(unresolved), stats

PRESERVED_ENTRY_KEYS = ("reviewStatus",)  # plus every definition* key

def merge_letter(letter, rows, existing):
    """New rows + existing file -> merged file dict and a delta record."""
    old_entries = {(e["strongNumber"], e["lexiconEntryId"]): e for e in (existing or {}).get("entries", [])}
    merged, delta = [], {"letter": letter, "entriesAdded": [], "entriesRemoved": [], "occurrencesAdded": 0,
                         "occurrencesRemoved": 0, "positionChanges": [], "entriesOld": len(old_entries),
                         "entriesNew": len(rows), "occurrencesOld": sum(len(e["occurrences"]) for e in old_entries.values()),
                         "occurrencesNew": sum(len(r["occurrences"]) for r in rows)}
    for row in rows:
        key = (row["strongNumber"], row["lexiconEntryId"])
        old = old_entries.pop(key, None)
        if old is None:
            delta["entriesAdded"].append({"strong": row["strongNumber"], "headword": row["headword"], "occurrences": len(row["occurrences"])})
            merged.append(row)
            continue
        keep = {k: v for k, v in old.items() if k in PRESERVED_ENTRY_KEYS or k.startswith("definition")}
        old_tok = {o["tokenId"]: o for o in old["occurrences"]}
        new_tok = {o["tokenId"] for o in row["occurrences"]}
        delta["occurrencesAdded"] += len(new_tok - old_tok.keys())
        delta["occurrencesRemoved"] += len(old_tok.keys() - new_tok)
        for o in row["occurrences"]:
            prev = old_tok.get(o["tokenId"])
            if prev and prev["tokenPosition"] != o["tokenPosition"]:
                delta["positionChanges"].append({"tokenId": o["tokenId"], "verseId": o["verseId"],
                                                 "old": prev["tokenPosition"], "new": o["tokenPosition"]})
        entry = dict(row)
        entry.update(keep)
        merged.append(entry)
    for old in old_entries.values():
        delta["entriesRemoved"].append({"strong": old["strongNumber"], "headword": old["headword"], "occurrences": len(old["occurrences"])})
    summary = letter_summary(merged)
    out = {k: v for k, v in (existing or {}).items() if k not in ("entries", "entryCount", "totalOccurrences", "status", "summary")}
    out.update({
        "letter": letter, "status": letter_status(summary),
        "scope": "MorphHB-attested-headwords-standard-and-ketiv-only",
        "source": {"morphhbRevision": MORPHHB_REV, "hebrewLexiconRevision": LEXICON_REV, "license": LICENSE},
        "tokenPositionSemantics": "1-based index in the written token stream of the verse; Qere note words take no position",
        "limitations": [
            "Attested MorphHB Strong references only; not a complete dictionary of unattested lexemes",
            "Unmapped or genuinely ambiguous Strong references cannot be assigned to an initial letter",
            "Qere alternatives are stored as qereVariants under the entry of their lemma (with the Ketiv tokenIds they replace when the alignment is 1:1); they are not occurrences and take no tokenPosition",
            "Machine lexicon joins and headwords are not independently scholarly reviewed"],
        "entryCount": len(merged), "totalOccurrences": sum(len(e["occurrences"]) for e in merged),
        "summary": summary, "entries": merged})
    # keep key order stable: letter, status, scope, source, ... then extras, then entries last
    ordered = {k: out[k] for k in ("letter", "status", "scope", "source", "tokenPositionSemantics", "limitations",
                                   "entryCount", "totalOccurrences", "summary")}
    ordered.update({k: v for k, v in out.items() if k not in ordered and k != "entries"})
    ordered["entries"] = merged
    return ordered, delta

def letter_summary(entries):
    v = lambda e, k: bool((e.get("definitionVerification") or {}).get(k))
    return {"entries": len(entries),
            "withDefinitionHe": sum(1 for e in entries if e.get("definitionHe")),
            "strongSourceChecked": sum(1 for e in entries if v(e, "strongSourceChecked")),
            "bdbSourceChecked": sum(1 for e in entries if v(e, "bdbSourceChecked")),
            "occurrenceCountChecked": sum(1 for e in entries if v(e, "occurrenceCountChecked")),
            "editoriallyApproved": sum(1 for e in entries if v(e, "editoriallyApproved"))}

def letter_status(s):
    n = s["entries"]
    if n and s["editoriallyApproved"] == n:
        return "editorially-approved"
    if n and s["withDefinitionHe"] == n and s["strongSourceChecked"] == n and s["bdbSourceChecked"] == n:
        return "source-cross-checked-pending-editorial-review"
    if n and s["withDefinitionHe"] == n:
        return "hebrew-glosses-drafted-pending-source-and-editorial-review"
    if s["withDefinitionHe"]:
        return "partially-defined-needs-human-review"
    return "machine-generated-needs-human-review"

def cmd_generate(args):
    p = paths(args.build)
    letters = LETTERS if args.all else "".join(args.letter or "")
    if not letters:
        raise SystemExit("give --letter X [--letter Y] or --all")
    for ch in letters:
        if ch not in LETTERS:
            raise SystemExit(f"not a Hebrew letter: {ch}")
    if not p["tokens"].exists():
        raise SystemExit("token stream missing; run import first")
    by_letter, unresolved, stats = generate_all(p["tokens"], p["lexicon"], p["qere"])
    alphabet = ROOT / "data" / "alphabet"
    deltas, written = [], []
    for letter in letters:
        existing_path = alphabet / f"{letter}.json"
        existing = read_json(existing_path) if existing_path.exists() else None
        merged, delta = merge_letter(letter, by_letter.get(letter, []), existing)
        deltas.append(delta)
        if args.write and write_json_if_changed(existing_path, merged):
            written.append(existing_path.name)
    unresolved_doc = {"status": "unassigned-to-letter", "note": "Strong references with no unambiguous lexicon join, over the whole corpus",
                      "entries": [{"lemmaRef": k, **v} for k, v in sorted(unresolved.items(), key=lambda kv: -kv[1]["tokenCount"])]}
    manifest = {"status": "machine-generated-needs-human-review",
                "sourceRevisions": {"morphhb": MORPHHB_REV, "hebrewLexicon": LEXICON_REV},
                "tokenPositionSemantics": "written-stream-no-qere",
                "letters": [], "totalEntries": 0, "totalOccurrences": 0}
    for letter in LETTERS:
        f = alphabet / f"{letter}.json"
        if letter in letters:
            d = merge_letter(letter, by_letter.get(letter, []), read_json(f) if f.exists() else None)[0]
        else:
            d = read_json(f)
        manifest["letters"].append({"letter": letter, "entryCount": d["entryCount"], "occurrenceCount": d["totalOccurrences"]})
        manifest["totalEntries"] += d["entryCount"]; manifest["totalOccurrences"] += d["totalOccurrences"]
    if args.write:
        if write_json_if_changed(alphabet / "unresolved.json", unresolved_doc): written.append("unresolved.json")
        if write_json_if_changed(alphabet / "manifest.json", manifest): written.append("manifest.json")
    p["reports"].mkdir(parents=True, exist_ok=True)
    report = {"mode": "write" if args.write else "dry-run", "stats": dict(stats), "deltas": deltas,
              "unresolvedTop": unresolved_doc["entries"][:25], "written": written}
    (p["reports"] / "generate-delta.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # compact terminal summary
    log(f"tokens {stats['tokens']:,} | assigned refs {stats['assignedRefs']:,} | unresolved refs {stats['unresolvedRefs']:,} "
        f"({len(unresolved)} lemma refs) | tokens without Strong {stats['tokensWithoutStrong']:,}")
    log("L | entries old→new (+added −removed) | occurrences old→new | position changes")
    for d in deltas:
        log(f"{d['letter']} | {d['entriesOld']}→{d['entriesNew']} (+{len(d['entriesAdded'])} −{len(d['entriesRemoved'])}) | "
            f"{d['occurrencesOld']:,}→{d['occurrencesNew']:,} | {len(d['positionChanges'])}")
    log(f"total entries {manifest['totalEntries']:,}, occurrences {manifest['totalOccurrences']:,}; "
        f"{'written: ' + ', '.join(written) if args.write else 'DRY RUN, nothing written'}; "
        f"full report build/reports/generate-delta.json")

# ------------------------------------------------------------------- audit

def xml_entry(xml, entry_id):
    m = re.search(r'<entry\b[^>]*\bid="' + re.escape(entry_id) + r'"[^>]*>([\s\S]*?)</entry>', xml)
    return m.group(1) if m else None

def xml_field(body, tag):
    m = re.search(r"<" + tag + r"(?:\s[^>]*)?>([\s\S]*?)</" + tag + ">", body)
    return m.group(1) if m else None

def xml_plain(s):
    s = re.sub(r"<[^>]*>", "", s)
    s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
    s = re.sub(r"&#(\d+);", lambda m: chr(int(m.group(1))), s)
    return re.sub(r"\s+", " ", s).strip()

def load_exceptions():
    return read_json(EXCEPTIONS_PATH) if EXCEPTIONS_PATH.exists() else {}

def cmd_audit(args):
    p = paths(args.build)
    letters = LETTERS if args.all else "".join(args.letter or "")
    if not letters:
        raise SystemExit("give --letter X or --all")
    if not p["tokens"].exists():
        raise SystemExit("token stream missing; run import first")
    tokens = {t["tokenId"]: t for t in iter_tokens(p["tokens"])}
    # newline="" keeps the source's CRLF line endings: stored excerpts are byte-exact copies of the XML.
    strong_xml = (p["lexicon"] / "HebrewStrong.xml").open(encoding="utf-8", newline="").read()
    bdb_xml = (p["lexicon"] / "BrownDriverBriggs.xml").open(encoding="utf-8", newline="").read()
    _, _, _, bdb_by_entry = load_lexicon(p["lexicon"])
    exceptions = load_exceptions()
    sidecar = {(r["verseId"], r["variantOrdinal"]): r for r in iter_tokens(p["qere"])} if p["qere"].exists() else None
    stored_variants = set()
    p["reports"].mkdir(parents=True, exist_ok=True)
    failed_total = 0
    log("L | entries | occurrences | occ failures (pos/form/lemma/morph/missing) | Strong/BDB excerpt failures | approved flags")
    for letter in letters:
        d = read_json(ROOT / "data" / "alphabet" / f"{letter}.json")
        rep = {"letter": letter, "checkedOccurrences": 0, "occurrenceFailures": [], "lexiconFailures": [], "flagFailures": [],
               "checkedQereVariants": 0, "qereFailures": []}
        kinds = Counter()
        for e in d["entries"]:
            for o in e["occurrences"]:
                rep["checkedOccurrences"] += 1
                t = tokens.get(o["tokenId"])
                if t is None:
                    kinds["missing"] += 1; rep["occurrenceFailures"].append({"tokenId": o["tokenId"], "kind": "missing-token"}); continue
                for field, kind in (("verseId", "verse"), ("tokenPosition", "pos"), ("form", "form"), ("lemmaRaw", "lemma"), ("morphRaw", "morph")):
                    if t.get(field) != o.get(field):
                        kinds[kind] += 1
                        rep["occurrenceFailures"].append({"tokenId": o["tokenId"], "verseId": o["verseId"], "kind": kind,
                                                          "stored": o.get(field), "source": t.get(field)})
            for v in e.get("qereVariants") or []:
                rep["checkedQereVariants"] += 1
                rep["qereFailures"] += qere_variant_failures(e, v, sidecar, tokens)
                stored_variants.add((v["verseId"], v["variantOrdinal"]))
            orig = e.get("definitionOriginalEnglish") or {}
            sid = "H" + e["strongNumber"]
            if orig.get("strong"):
                body = xml_entry(strong_xml, sid)
                if body is None:
                    rep["lexiconFailures"].append({"entry": sid, "kind": "strong-missing"})
                else:
                    for tag in ("source", "meaning", "usage"):
                        src = xml_field(body, tag)
                        stored = orig["strong"].get(tag + "Xml")
                        if stored is not None and (src or "") != stored:
                            rep["lexiconFailures"].append({"entry": sid, "kind": f"strong-{tag}-xml-differs"})
            if orig.get("bdb"):
                bid = orig["bdb"].get("entryId")
                via = exceptions.get(sid, {}).get("indexVia", sid)
                expected_bid = bdb_by_entry_for_strong(via, bdb_by_entry, p["lexicon"])
                if expected_bid and bid != expected_bid:
                    rep["lexiconFailures"].append({"entry": sid, "kind": "bdb-id-not-in-index", "stored": bid, "index": expected_bid})
                body = xml_entry(bdb_xml, bid) if bid else None
                excerpt = body.split("<status", 1)[0].strip() if body else None
                if excerpt is None:
                    rep["lexiconFailures"].append({"entry": sid, "kind": "bdb-missing", "stored": bid})
                elif excerpt != orig["bdb"].get("entryBodyXml"):
                    rep["lexiconFailures"].append({"entry": sid, "kind": "bdb-excerpt-differs"})
            ver = e.get("definitionVerification") or {}
            if ver.get("editoriallyApproved") and e.get("definitionReviewStatus") != "approved":
                rep["flagFailures"].append({"entry": sid, "kind": "approved-flag-without-approved-status"})
        rep["occurrenceFailureKinds"] = dict(kinds)
        rep["pass"] = not (rep["occurrenceFailures"] or rep["lexiconFailures"] or rep["flagFailures"] or rep["qereFailures"])
        failed_total += 0 if rep["pass"] else 1
        (p["reports"] / f"audit-{letter}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        log(f"{letter} | {len(d['entries'])} | {rep['checkedOccurrences']:,} | {len(rep['occurrenceFailures'])} "
            f"({kinds['pos']}/{kinds['form']}/{kinds['lemma']}/{kinds['morph']}/{kinds['missing']}) | "
            f"{len(rep['lexiconFailures'])} | {len(rep['flagFailures'])} | qere {rep['checkedQereVariants']}/"
            f"{len(rep['qereFailures'])} {'PASS' if rep['pass'] else 'FAIL'}")
    if args.all and sidecar is not None:
        # every Qere reading is stored under an entry or listed in unresolved.json as a Qere-only lemma
        listed = {x for u in read_json(ROOT / "data" / "alphabet" / "unresolved.json")["entries"]
                  for x in u.get("qereVariants", [])}
        missing = [k for k in sidecar if k not in stored_variants and f"{k[0]}#{k[1]}" not in listed]
        log(f"Qere sidecar: {len(sidecar)} readings, {len(stored_variants)} stored under entries, "
            f"{len(listed)} listed in unresolved.json, {len(missing)} neither")
        if missing:
            failed_total += 1
            log("  not stored: " + ", ".join(f"{v}#{o}" for v, o in missing[:10]))
    elif sidecar is None:
        log("Qere sidecar missing (run import): qereVariants not checked")
    if args.all and cmd_validate(args):
        failed_total += 1
    log(f"{len(letters) - failed_total}/{len(letters)} letters pass; reports in build/reports/audit-<letter>.json")
    return 1 if failed_total else 0

def qere_variant_failures(entry, v, sidecar, tokens):
    """A stored Qere variant must equal its sidecar record and belong to this entry by lemma."""
    where = {"entry": "H" + entry["strongNumber"], "verseId": v.get("verseId"), "variantOrdinal": v.get("variantOrdinal")}
    if sidecar is None:
        return [dict(where, kind="no-sidecar")]
    src = sidecar.get((v.get("verseId"), v.get("variantOrdinal")))
    if src is None:
        return [dict(where, kind="not-in-sidecar")]
    fails = []
    if qere_record(src, v.get("matchedWords", [])) != v:
        fails.append(dict(where, kind="differs-from-sidecar"))
    if v.get("matchedWords"):
        for i in v["matchedWords"]:
            numbers = [n for n, _ in lemma_refs(src["words"][i].get("lemmaRaw"))] if i < len(src["words"]) else []
            if entry["strongNumber"] not in numbers:
                fails.append(dict(where, kind="lemma-not-this-entry", word=i))
    else:   # no word of the reading resolves to an entry: filed under the entry of the Ketiv it replaces
        own = {o["tokenId"] for o in entry["occurrences"]}
        if not own & set(src.get("ketivSpan", [])):
            fails.append(dict(where, kind="unmatched-reading-not-on-its-ketiv"))
        if any(entry["strongNumber"] in [n for n, _ in lemma_refs(w.get("lemmaRaw"))] for w in src["words"]):
            fails.append(dict(where, kind="matching-word-not-marked"))
    for t in src.get("ketivSpan", []):
        if tokens.get(t, {}).get("readingType") != "ketiv":
            fails.append(dict(where, kind="ketiv-span-not-ketiv", tokenId=t))
    return fails

_strong_to_entry_cache = {}

def bdb_by_entry_for_strong(strong_id, bdb_by_entry, lexicon_dir):
    """Strong id ('H2053') -> BDB id through LexicalIndex xref strong=..., None if ambiguous/absent."""
    if not _strong_to_entry_cache:
        _, strong_index, _, _ = load_lexicon(lexicon_dir)
        _strong_to_entry_cache.update(strong_index)
    ids = _strong_to_entry_cache.get(strong_id.lstrip("H"), ())
    bdbs = {bdb_by_entry.get(i) for i in ids} - {None}
    return next(iter(bdbs)) if len(bdbs) == 1 else None

# --------------------------------------------- worksheet / enrich / lint

FINALS = str.maketrans("ךםןףץ", "כמנפצ")
HEDGES = ("כנראה", "ייתכן", "אינו ודאי", "אינה ודאית", "לא ודאי", "לא ודאית", "מסופק", "מסופקת")
PREFIXES = "והבכלמש"
STRONG_RAW = f"https://raw.githubusercontent.com/openscriptures/HebrewLexicon/{LEXICON_REV}/HebrewStrong.xml"
BDB_RAW = f"https://raw.githubusercontent.com/openscriptures/HebrewLexicon/{LEXICON_REV}/BrownDriverBriggs.xml"
VERIFY_METHOD = ("Strong and BDB XML matched against pinned revisions; Hebrew definitions are drafts pending "
                 "editorial review. MorphHB token fields checked directly.")

def letter_path(letter):
    return ROOT / "data" / "alphabet" / f"{letter}.json"

def read_xml_exact(path):
    # newline="" keeps CRLF: stored excerpts must be byte-exact copies of the XML.
    with Path(path).open(encoding="utf-8", newline="") as fh:
        return fh.read()

def morph_pos(occ, number):
    """Part-of-speech code of the segment of morphRaw that carries Strong `number`:
    'Nc', 'Np' + type (Npm/Npf/Npl), 'Vq' (verb + stem), 'Aa', 'R' ...; Aramaic gets 'A:'."""
    lem, morph = (occ.get("lemmaRaw") or "").split("/"), occ.get("morphRaw") or ""
    if not morph:
        return "?"
    lang, segs = morph[0], morph[1:].split("/")
    idx = next((i for i, s in enumerate(lem) if re.match(r"\s*0*" + number + r"\b", s)), len(lem) - 1)
    seg = segs[idx] if idx < len(segs) else segs[-1]
    code = seg[:3] if seg.startswith("Np") else seg[:2] if seg[:1] in "NVAP" else seg[:1]
    return ("A:" if lang == "A" else "") + code

def entry_pos(entry):
    c = Counter(morph_pos(o, entry["strongNumber"]) for o in entry["occurrences"])
    return c.most_common(1)[0][0] if c else "?"

class Sources:
    """Pinned Strong + BDB XML and the LexicalIndex xref map, loaded once."""
    def __init__(self, lexicon_dir):
        self.strong_xml = read_xml_exact(lexicon_dir / "HebrewStrong.xml")
        self.bdb_xml = read_xml_exact(lexicon_dir / "BrownDriverBriggs.xml")
        self.entries, self.strong_index, _, self.bdb_by_entry = load_lexicon(lexicon_dir)

    def strong(self, number):
        body = xml_entry(self.strong_xml, "H" + number)
        if body is None:
            return None
        w = re.search(r'<w\b[^>]*\bpos="([^"]*)"', body)
        raw = {tag: xml_field(body, tag) or "" for tag in ("source", "meaning", "usage")}
        return {"pos": w.group(1) if w else "", "raw": raw, "plain": {k: xml_plain(v) for k, v in raw.items()}}

    def bdb(self, lex_id):
        bid = self.bdb_by_entry.get(lex_id)
        body = xml_entry(self.bdb_xml, bid) if bid else None
        if body is None:
            return None
        return {"entryId": bid, "entryBodyXml": body.split("<status", 1)[0].strip()}

def tsv_cell(s, limit=None):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s[:limit - 1] + "…" if limit and len(s) > limit else s

def cmd_worksheet(args):
    p = paths(args.build)
    src = Sources(p["lexicon"])
    d = read_json(letter_path(args.letter))
    out = p["build"] / "worksheets" / f"{args.letter}.tsv"
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = ["strong\tlexId\theadword\tpos\tcount\tmeaning\tusage\tbdb\tverse"]
    missing = Counter()
    for e in d["entries"]:
        st, bdb = src.strong(e["strongNumber"]), src.bdb(e["lexiconEntryId"])
        missing["strong"] += st is None
        missing["bdb"] += bdb is None
        pos = entry_pos(e) + ("|" + st["pos"] if st and st["pos"] else "")
        lines.append("\t".join([e["strongNumber"], e["lexiconEntryId"], e["headword"], pos, str(len(e["occurrences"])),
                                tsv_cell(st and st["plain"]["meaning"], args.width),
                                tsv_cell(st and st["plain"]["usage"], args.width),
                                tsv_cell(bdb and xml_plain(bdb["entryBodyXml"]), args.bdb_width),
                                e["occurrences"][0]["verseId"] if e["occurrences"] else ""]))
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log(f"{args.letter}: {len(d['entries'])} rows -> {out.relative_to(p['build'].parent) if out.is_relative_to(p['build'].parent) else out} "
        f"(no Strong {missing['strong']}, no BDB {missing['bdb']})")

def parse_drafts(path):
    """'strong|lexId|gloss' lines -> {(strong, lexId): gloss}; '#' comments and blanks ignored."""
    drafts, errors = {}, []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = [x.strip() for x in line.split("|", 2)]
        if len(parts) != 3 or not parts[0].isdigit() or not parts[1] or not parts[2]:
            errors.append(f"line {n}: malformed")
            continue
        key = (str(int(parts[0])), parts[1])
        if key in drafts:
            errors.append(f"line {n}: duplicate {key}")
        drafts[key] = parts[2]
    return drafts, errors

def audit_passed(p, letter, total):
    f = p["reports"] / f"audit-{letter}.json"
    if not f.exists():
        return False
    rep = read_json(f)
    return bool(rep.get("pass")) and rep.get("checkedOccurrences") == total

def build_definition(entry, gloss, strong, bdb, occ_checked, exception=None):
    """Definition fields in the format of the ה/ו letters. Flags are true only for sources actually found."""
    number = entry["strongNumber"]
    hedged = any(h in gloss for h in HEDGES)
    both = strong is not None and bdb is not None
    fields = {
        "definitionHe": gloss,
        "definitionEn": strong["plain"]["meaning"] if strong else "",
        "definitionSource": {"name": "Strong’s Hebrew Dictionary (via Open Scriptures HebrewLexicon)",
                             "url": "https://github.com/openscriptures/HebrewLexicon",
                             "strongUrl": f"https://biblehub.com/hebrew/{number}.htm", "strongNumber": number},
        "definitionReviewStatus": "source-checked-pending-editorial-review" if both else "draft",
        "definitionConfidence": "uncertain" if hedged else "source-based",
        "definitionVerification": {
            "sources": [f"https://biblehub.com/hebrew/{number}.htm"],
            "dictionaries": [n for n, s in (("Strong", strong), ("Brown-Driver-Briggs", bdb)) if s is not None],
            "method": VERIFY_METHOD, "editoriallyApproved": False,
            "strongSourceChecked": strong is not None, "bdbSourceChecked": bdb is not None,
            "occurrenceCountChecked": bool(occ_checked)},
        "definitionOriginalEnglish": {},
    }
    if exception:
        fields["definitionNote"] = exception
    if strong:
        fields["definitionOriginalEnglish"]["strong"] = {
            **strong["plain"], "sourceUrl": STRONG_RAW, "entryId": "H" + number, "license": LICENSE,
            "format": "plain-text extraction of XML source, meaning and usage nodes", "verifiedAgainstSource": True,
            "sourceXml": strong["raw"]["source"], "meaningXml": strong["raw"]["meaning"],
            "usageXml": strong["raw"]["usage"], "sourceRevision": LEXICON_REV}
    if bdb:
        fields["definitionOriginalEnglish"]["bdb"] = {
            "entryId": bdb["entryId"], "entryBodyXml": bdb["entryBodyXml"], "sourceUrl": BDB_RAW, "license": LICENSE,
            "verifiedAgainstSource": True, "sourceFormat": "BDB XML entry body excluding status tag",
            "sourceRevision": LEXICON_REV, "verificationNote": "Matched pinned LexicalIndex and BDB source excerpt.",
            "scope": "lexical-opening-excerpt"}
    return fields

def cmd_enrich(args):
    p = paths(args.build)
    path = letter_path(args.letter)
    d = read_json(path)
    occ_before = json.dumps([e["occurrences"] for e in d["entries"]], ensure_ascii=False)
    n_entries, n_occ = len(d["entries"]), sum(len(e["occurrences"]) for e in d["entries"])
    drafts, errors = parse_drafts(args.drafts)
    src = Sources(p["lexicon"])
    exceptions = load_exceptions()
    occ_checked = audit_passed(p, args.letter, n_occ)
    keys = {(e["strongNumber"], e["lexiconEntryId"]) for e in d["entries"]}
    errors += [f"draft for unknown entry {k}" for k in sorted(set(drafts) - keys)]
    rep = {"letter": args.letter, "occurrenceCountChecked": occ_checked, "errors": errors,
           "exceptions": [], "withoutDraft": [], "enriched": 0}
    for e in d["entries"]:
        key = (e["strongNumber"], e["lexiconEntryId"])
        if key not in drafts:
            rep["withoutDraft"].append(f"{key[0]}|{key[1]}|{e['headword']}")
            continue
        strong, bdb = src.strong(e["strongNumber"]), src.bdb(e["lexiconEntryId"])
        kept = editorial_state(e, drafts[key])
        note = None
        if strong is None or bdb is None:
            exc = exceptions.get("H" + e["strongNumber"])
            missing = [n for n, s in (("Strong", strong), ("BDB", bdb)) if s is None]
            note = (f"{' and '.join(missing)} entry not found for H{e['strongNumber']} / {e['lexiconEntryId']} "
                    f"in the pinned lexicon; no mapping was invented."
                    + (f" Documented exception: {exc['reason']}" if exc else ""))
            rep["exceptions"].append({"entry": "H" + e["strongNumber"], "lexiconEntryId": e["lexiconEntryId"],
                                      "headword": e["headword"], "missing": missing})
        for k in [k for k in e if k.startswith("definition")]:
            del e[k]
        e.update(build_definition(e, drafts[key], strong, bdb, occ_checked, note))
        restore_editorial_state(e, kept)
        rep["enriched"] += 1
    assert len(d["entries"]) == n_entries, "entry count changed"
    assert sum(len(e["occurrences"]) for e in d["entries"]) == n_occ, "occurrence count changed"
    assert json.dumps([e["occurrences"] for e in d["entries"]], ensure_ascii=False) == occ_before, "occurrences changed"
    summary = letter_summary(d["entries"])
    d["summary"], d["status"] = summary, letter_status(summary)
    p["reports"].mkdir(parents=True, exist_ok=True)
    (p["reports"] / f"enrich-{args.letter}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if errors:
        for err in errors[:10]:
            log("ERROR " + err)
        raise SystemExit(f"{len(errors)} draft errors; nothing written (build/reports/enrich-{args.letter}.json)")
    changed = write_json_if_changed(path, d)
    log(f"{args.letter}: enriched {rep['enriched']}/{n_entries}, without draft {len(rep['withoutDraft'])}, "
        f"source exceptions {len(rep['exceptions'])}, occurrenceCountChecked={occ_checked}; "
        f"{'written' if changed else 'unchanged'}; status {d['status']}")
    for x in rep["exceptions"][:10]:
        log(f"  exception {x['entry']} {x['lexiconEntryId']} {x['headword']}: missing {'/'.join(x['missing'])}")

def norm_cons(word):
    return consonants(word).translate(FINALS)

def repeats_headword(gloss, headword, name=False):
    """The gloss explains the word with the word itself. A gentilic may name its town or ancestor ("native of Aroer") and a
    name its other spelling (Zephon / Ziphion): that is the explanation, so for names only the headword itself counts, not
    a word that differs from it in a vowel letter."""
    head = norm_cons(headword)
    if len(head) < 2:
        return False
    head_m = head[0] + head[1:].replace("ו", "").replace("י", "")
    for word in re.findall(r"[֐-׿]+", gloss):
        w = norm_cons(word)
        cands = {w}
        # A two-letter headword is hidden inside unrelated words (ים in מים, שמים, מלכים): strip fewer letters for it.
        prefixes = PREFIXES if len(head) > 2 else "" if name else "והבכל"
        while len(w) > len(head) and w[0] in prefixes:
            w = w[1:]
            cands.add(w)
        if head in cands:
            return True
        if not name and len(head_m) >= 3 and any(c[0] + c[1:].replace("ו", "").replace("י", "") == head_m for c in cands if c):
            return True
    return False

def is_name(pos):
    return "Np" in pos or "Ng" in pos

def sentence_count(gloss):
    return len([s for s in re.split(r"[.!?](?:\s|$)", gloss) if s.strip()])

_sense_counts = {}

def sense_count(e):
    """Number of senses of the entry in data/lexicon/<letter>.txt (0 when it has no extended entry)."""
    if not _sense_counts:
        _sense_counts[None] = 0
        for f in (ROOT / "data" / "lexicon").glob("?.txt"):
            key = None
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.startswith("@"):
                    key = tuple(line[1:].split("|")[:2])
                elif line.startswith("S|"):
                    _sense_counts[key] = _sense_counts.get(key, 0) + 1
    return _sense_counts.get((e.get("strongNumber"), e.get("lexiconEntryId")), 0)

def lint_entry(e):
    gloss = (e.get("definitionHe") or "").strip()
    if not gloss:
        return ["missing"]
    issues = []
    if repeats_headword(gloss, e["headword"], is_name(entry_pos(e))):
        issues.append("repeats-headword")
    if sentence_count(gloss) > 2:
        issues.append("more-than-two-sentences")
    if len(gloss) > 160 and not (len(gloss) <= 220 and sense_count(e) >= 4):   # DEFINITION_STYLE_GUIDE.md
        issues.append("over-160-chars")
    if "Np" in entry_pos(e) and len(re.findall(r"[֐-׿]+", gloss)) < 4:
        issues.append("proper-name-without-context")
    return issues

def cmd_lint(args):
    d = read_json(letter_path(args.letter))
    bad = [(e, lint_entry(e)) for e in d["entries"]]
    bad = [(e, i) for e, i in bad if i]
    for e, issues in bad[:args.max]:
        log(f"{e['strongNumber']}|{e['lexiconEntryId']}|{e['headword']}: {','.join(issues)} :: {e.get('definitionHe', '')}")
    log(f"{args.letter}: {len(bad)} of {len(d['entries'])} entries with lint violations")
    return 1 if bad else 0

# --------------------------------------------------------- editorial review
# The editor's decisions are the only way an entry becomes editoriallyApproved.
# No command approves in bulk: every approval is one explicit line naming one entry.

EDITORIAL_NOTE = "Editorial review"
DECISIONS = ("approve", "edit", "reject", "uncertain")
SHEET_WORDS = {"approve": "approve", "אשר": "approve", "מאושר": "approve", "✓": "approve",
               "edit": "edit", "ערוך": "edit", "תקן": "edit",
               "reject": "reject", "דחה": "reject", "נדחה": "reject",
               "uncertain": "uncertain", "ספק": "uncertain", "מסופק": "uncertain"}
SHEET_HEADERS = ["Strong", "מזהה", "ערך", "חלק דיבר", "היקרויות", "Strong (אנגלית)", "BDB (פתיחה)",
                 "פירוש עברי", "ודאות", "דגלי lint", "דוגמה", "הכרעה"]

def editorial_state(e, new_gloss):
    """What enrich must keep: an approval while the gloss is unchanged, and the editor's note."""
    v = e.get("definitionVerification") or {}
    note = e.get("definitionNote") or ""
    state = {"note": note if note.startswith(EDITORIAL_NOTE) else None}
    if v.get("editoriallyApproved") and e.get("definitionHe") == new_gloss:
        state.update(approved=True, reviewedBy=v.get("reviewedBy"), reviewedAt=v.get("reviewedAt"))
    elif v.get("aiDecision") and e.get("definitionHe") == new_gloss:
        state.update(aiDecision=v["aiDecision"])
    return state

def restore_editorial_state(e, state):
    if state.get("note"):
        e["definitionNote"] = state["note"]
    if state.get("approved"):
        mark_approved(e, state["reviewedBy"], state["reviewedAt"])
    elif state.get("aiDecision"):
        mark_ai_decided(e, state["aiDecision"])

AI_DECIDER = "Claude (AI)"

def mark_ai_decided(e, decision):
    """Claude's researched decision at the owner's request: a status of its own, never an editorial approval."""
    if decision["decision"] in ("approve", "edit"):
        e["definitionReviewStatus"] = "ai-decided"
    e["definitionVerification"]["aiDecision"] = decision

def mark_approved(e, reviewer, when):
    e["definitionReviewStatus"] = "approved"
    v = e["definitionVerification"]
    v.update(editoriallyApproved=True, reviewedBy=reviewer, reviewedAt=when)

def md_cell(s, limit=None):
    return tsv_cell(s, limit).replace("|", "\\|")

def cmd_review_sheet(args):
    d = read_json(letter_path(args.letter))
    out = Path(args.out or ROOT / "reviews" / f"{args.letter}.md")
    rows = []
    for e in d["entries"]:
        strong = (e.get("definitionOriginalEnglish") or {}).get("strong") or {}
        bdb = (e.get("definitionOriginalEnglish") or {}).get("bdb") or {}
        occ = e.get("occurrences") or []
        approved = (e.get("definitionVerification") or {}).get("editoriallyApproved")
        rows.append([e["strongNumber"], e["lexiconEntryId"], e["headword"], entry_pos(e), str(len(occ)),
                     md_cell(strong.get("meaning"), 80), md_cell(xml_plain(bdb.get("entryBodyXml", "")), 120),
                     md_cell(e.get("definitionHe")), e.get("definitionConfidence", ""),
                     ",".join(lint_entry(e)), occ[0]["verseId"] if occ else "", "approve" if approved else ""])
    head = (f"# {args.letter} — גיליון הכרעה עריכתית\n\n"
            f"נוצר על ידי `python3 scripts/concordance.py review-sheet --letter {args.letter}`. "
            f"ממלאים רק את עמודת ״הכרעה״, לפי `docs/EDITORIAL_REVIEW.md`: `approve`, `edit: <פירוש חדש>`, "
            f"`reject: <סיבה>`, `uncertain: <הערה>`, או ריק לדילוג.\n\n"
            f"{len(rows)} ערכים.\n\n")
    table = ["| " + " | ".join(SHEET_HEADERS) + " |", "|" + "---|" * len(SHEET_HEADERS)]
    table += ["| " + " | ".join(r) + " |" for r in rows]
    out.parent.mkdir(parents=True, exist_ok=True)
    changed = write_text_if_changed(out, head + "\n".join(table) + "\n")
    log(f"{args.letter}: {len(rows)} rows -> {out} ({'written' if changed else 'unchanged'})")

def write_text_if_changed(path, text):
    path = Path(path)
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True

def split_md_row(line):
    cells = re.split(r"(?<!\\)\|", line.strip())[1:-1]
    return [c.strip().replace("\\|", "|") for c in cells]

def parse_sheet_decision(cell):
    """'approve' / 'edit: גלוס' / 'דחה: סיבה' ... -> (decision, text) or None for an empty cell."""
    cell = cell.strip()
    if not cell:
        return None
    word, _, text = cell.partition(":")
    kind = SHEET_WORDS.get(word.strip().lower())
    if kind is None:
        raise ValueError(f"unknown decision {cell!r}")
    if kind != "approve" and not text.strip():
        raise ValueError(f"{kind} needs text after ':'")
    return kind, text.strip()

def cmd_decisions_from_sheet(args):
    sheet = Path(args.sheet or ROOT / "reviews" / f"{args.letter}.md")
    out = Path(args.out or ROOT / "reviews" / f"{args.letter}-decisions.txt")
    lines, errors = [], []
    rows = [split_md_row(l) for l in sheet.read_text(encoding="utf-8").splitlines() if l.startswith("|")]
    if not rows or rows[0] != SHEET_HEADERS:
        raise SystemExit(f"{sheet}: header row differs from review-sheet's")
    for n, r in enumerate(rows[2:], 1):
        try:
            dec = parse_sheet_decision(r[-1])
        except ValueError as ex:
            errors.append(f"row {n} ({r[0]}|{r[1]}): {ex}"); continue
        if dec:
            lines.append("|".join([r[0], r[1], dec[0]] + ([dec[1]] if dec[1] else [])))
    for err in errors[:10]:
        log("ERROR " + err)
    if errors:
        raise SystemExit(f"{len(errors)} sheet errors; nothing written")
    write_text_if_changed(out, "".join(l + "\n" for l in lines))
    log(f"{args.letter}: {len(lines)} decisions -> {out}")

def parse_decisions(path):
    """'strong|lexId|approve', '…|edit|<gloss>', '…|reject|<reason>', '…|uncertain|<note>'."""
    out, errors = {}, []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = [x.strip() for x in line.split("|", 3)]
        if len(parts) < 3 or not parts[0].isdigit() or not parts[1] or parts[2] not in DECISIONS:
            errors.append(f"line {n}: malformed"); continue
        text = parts[3] if len(parts) == 4 else ""
        if parts[2] != "approve" and not text:
            errors.append(f"line {n}: {parts[2]} needs text"); continue
        key = (str(int(parts[0])), parts[1])
        if key in out:
            errors.append(f"line {n}: duplicate {key}")
        out[key] = (parts[2], text)
    return out, errors

def update_draft_line(drafts_path, key, gloss):
    path = Path(drafts_path)
    lines = path.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        parts = [x.strip() for x in line.split("|", 2)]
        if len(parts) == 3 and parts[0].isdigit() and (str(int(parts[0])), parts[1]) == key:
            lines[i] = f"{parts[0]}|{parts[1]}|{gloss}"
            break
    else:
        lines.append(f"{key[0]}|{key[1]}|{gloss}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

def cmd_approve(args):
    from datetime import date
    p = paths(args.build)
    path = letter_path(args.letter)
    d = read_json(path)
    decisions, errors = parse_decisions(args.decisions)
    by_key = {(e["strongNumber"], e["lexiconEntryId"]): e for e in d["entries"]}
    errors += [f"decision for unknown entry {k}" for k in sorted(set(decisions) - set(by_key))]
    if errors:
        for err in errors[:10]:
            log("ERROR " + err)
        raise SystemExit(f"{len(errors)} decision errors; nothing written")
    when = args.date or date.today().isoformat()
    drafts_path = Path(args.drafts or ROOT / "data" / "drafts" / f"{args.letter}.txt")
    counts, refused, edits = Counter(), [], {}
    for key, (kind, text) in decisions.items():
        e = by_key[key]
        v = e.get("definitionVerification") or {}
        if kind in ("approve", "edit"):
            if not v.get("strongSourceChecked"):
                refused.append(f"{key[0]}|{key[1]}: strongSourceChecked is false"); continue
            if kind == "edit" and e.get("definitionHe") != text:
                trial = dict(e, definitionHe=text)
                if lint_entry(trial):
                    refused.append(f"{key[0]}|{key[1]}: edit has lint flags {','.join(lint_entry(trial))}"); continue
                e["definitionHe"] = text
                e["definitionConfidence"] = "uncertain" if any(h in text for h in HEDGES) else "source-based"
                edits[key] = text
                v["editoriallyApproved"] = False
            if v.get("editoriallyApproved"):
                counts["unchanged"] += 1; continue
            flags = lint_entry(e)
            if flags:
                refused.append(f"{key[0]}|{key[1]}: open lint flags {','.join(flags)}"); continue
            mark_approved(e, args.reviewer, when)
            counts["edited" if kind == "edit" else "approved"] += 1
        else:
            note = f"{EDITORIAL_NOTE} ({kind}, {when}, {args.reviewer}): {text}"
            if e.get("definitionNote") == note and not v.get("editoriallyApproved"):
                counts["unchanged"] += 1; continue
            if v.get("editoriallyApproved"):
                v.update(editoriallyApproved=False)
                v.pop("reviewedBy", None); v.pop("reviewedAt", None)
                e["definitionReviewStatus"] = ("source-checked-pending-editorial-review"
                                               if v.get("strongSourceChecked") and v.get("bdbSourceChecked") else "draft")
            e["definitionNote"] = note
            counts[kind] += 1
    summary = letter_summary(d["entries"])
    d["summary"], d["status"] = summary, letter_status(summary)
    if refused and args.strict:
        for r in refused[:10]:
            log("REFUSED " + r)
        raise SystemExit(f"{len(refused)} refused with --strict; nothing written")
    changed = write_json_if_changed(path, d)
    for key, gloss in edits.items():
        update_draft_line(drafts_path, key, gloss)
    p["reports"].mkdir(parents=True, exist_ok=True)
    write_json_if_changed(p["reports"] / f"approve-{args.letter}.json",
                          {"letter": args.letter, "reviewer": args.reviewer, "date": when,
                           "counts": dict(counts), "refused": refused})
    log(f"{args.letter}: " + ", ".join(f"{k} {counts[k]}" for k in ("approved", "edited", "reject", "uncertain", "unchanged"))
        + f", refused {len(refused)}; {'written' if changed else 'unchanged'}; "
        f"approved in letter {summary['editoriallyApproved']}/{summary['entries']}")
    for r in refused[:10]:
        log("  refused " + r)
    return 1 if refused else 0

def parse_ai_decisions(path):
    """'strong|lexId|approve|<sources>', 'strong|lexId|edit|<gloss>|<sources>',
    'strong|lexId|uncertain|<note>|<sources>'. Sources are required on every line."""
    out, errors = {}, []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = [x.strip() for x in line.split("|")]
        if len(parts) < 4 or not parts[0].isdigit() or parts[2] not in ("approve", "edit", "uncertain"):
            errors.append(f"line {n}: malformed"); continue
        want = 4 if parts[2] == "approve" else 5
        if len(parts) != want or not all(parts[3:]):
            errors.append(f"line {n}: {parts[2]} needs {want - 3} text field(s) incl. sources"); continue
        key = (str(int(parts[0])), parts[1])
        if key in out:
            errors.append(f"line {n}: duplicate {key}")
        out[key] = (parts[2], parts[3] if want == 5 else "", parts[-1])
    return out, errors

def cmd_ai_decide(args):
    from datetime import date
    p = paths(args.build)
    path = letter_path(args.letter)
    d = read_json(path)
    decisions, errors = parse_ai_decisions(args.decisions)
    by_key = {(e["strongNumber"], e["lexiconEntryId"]): e for e in d["entries"]}
    errors += [f"decision for unknown entry {k}" for k in sorted(set(decisions) - set(by_key))]
    if errors:
        for err in errors[:10]:
            log("ERROR " + err)
        raise SystemExit(f"{len(errors)} decision errors; nothing written")
    when = args.date or date.today().isoformat()
    drafts_path = Path(args.drafts or ROOT / "data" / "drafts" / f"{args.letter}.txt")
    counts, refused, edits = Counter(), [], {}
    for key, (kind, text, sources) in decisions.items():
        e = by_key[key]
        v = e.get("definitionVerification") or {}
        if v.get("editoriallyApproved"):
            counts["humanApprovedKept"] += 1; continue          # a human editor's decision wins
        if not v.get("strongSourceChecked"):
            refused.append(f"{key[0]}|{key[1]}: strongSourceChecked is false"); continue
        gloss = text if kind == "edit" else e.get("definitionHe", "")
        flags = lint_entry(dict(e, definitionHe=gloss))
        if kind != "uncertain" and flags:
            refused.append(f"{key[0]}|{key[1]}: lint flags {','.join(flags)}"); continue
        decision = {"decision": kind, "by": AI_DECIDER, "at": when, "requestedBy": "project owner",
                    "sources": sources}
        if kind == "uncertain":
            decision["note"] = text
        old = v.get("aiDecision")
        if old and {k: v2 for k, v2 in old.items() if k != "at"} == {k: v2 for k, v2 in decision.items() if k != "at"} \
                and e.get("definitionHe") == gloss:
            counts["unchanged"] += 1; continue
        if kind == "edit" and e.get("definitionHe") != gloss:
            e["definitionHe"] = gloss
            e["definitionConfidence"] = "uncertain" if any(h in gloss for h in HEDGES) else "source-based"
            edits[key] = gloss
        mark_ai_decided(e, decision)
        counts[kind] += 1
    summary = letter_summary(d["entries"])
    d["summary"], d["status"] = summary, letter_status(summary)
    changed = write_json_if_changed(path, d)
    for key, gloss in edits.items():
        update_draft_line(drafts_path, key, gloss)
    p["reports"].mkdir(parents=True, exist_ok=True)
    write_json_if_changed(p["reports"] / f"ai-decide-{args.letter}.json",
                          {"letter": args.letter, "date": when, "counts": dict(counts), "refused": refused})
    n_ai = sum(1 for e in d["entries"] if e.get("definitionReviewStatus") == "ai-decided")
    log(f"{args.letter}: " + ", ".join(f"{k} {counts[k]}" for k in ("approve", "edit", "uncertain", "unchanged", "humanApprovedKept"))
        + f", refused {len(refused)}; {'written' if changed else 'unchanged'}; ai-decided in letter {n_ai}/{len(d['entries'])}")
    for r in refused[:10]:
        log("  refused " + r)
    return 1 if refused else 0

# ---------------------------------------------------------------- validate
# A small JSON Schema subset (type, enum, const, pattern, minLength, minimum, required,
# properties, additionalProperties, items, minItems, $ref to a sibling file or #/$defs)
# so validation runs without third-party packages. schemas/*.json use nothing else.

SCHEMA_DIR = ROOT / "schemas"
_JSON_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}

class SchemaValidator:
    def __init__(self, schema_dir=SCHEMA_DIR):
        self.dir = Path(schema_dir)
        self.files, self.patterns = {}, {}

    def load(self, name):
        if name not in self.files:
            self.files[name] = read_json(self.dir / name)
        return self.files[name]

    def resolve(self, ref, doc_name):
        name, _, frag = ref.partition("#")
        name = name or doc_name
        node = self.load(name)
        for part in [x for x in frag.split("/") if x]:
            node = node[part]
        return node, name

    def errors(self, value, schema, doc_name, path="$", out=None, limit=50):
        out = [] if out is None else out
        if len(out) >= limit:
            return out
        if "$ref" in schema:
            target, name = self.resolve(schema["$ref"], doc_name)
            return self.errors(value, target, name, path, out, limit)
        t = schema.get("type")
        if t is not None:
            types = t if isinstance(t, list) else [t]
            ok = any((isinstance(value, int) and not isinstance(value, bool)) if x == "integer"
                     else isinstance(value, _JSON_TYPES[x]) and not (x != "boolean" and isinstance(value, bool))
                     for x in types)
            if not ok:
                out.append(f"{path}: expected {t}, got {type(value).__name__}"); return out
        if "const" in schema and value != schema["const"]:
            out.append(f"{path}: expected {schema['const']!r}")
        if "enum" in schema and value not in schema["enum"]:
            out.append(f"{path}: {value!r} not in enum")
        if isinstance(value, str):
            if len(value) < schema.get("minLength", 0):
                out.append(f"{path}: shorter than {schema['minLength']}")
            if "pattern" in schema:
                rx = self.patterns.setdefault(schema["pattern"], re.compile(schema["pattern"]))
                if not rx.search(value):
                    out.append(f"{path}: {value!r} does not match {schema['pattern']}")
        if isinstance(value, int) and not isinstance(value, bool) and value < schema.get("minimum", value):
            out.append(f"{path}: below minimum {schema['minimum']}")
        if isinstance(value, dict):
            for k in schema.get("required", []):
                if k not in value:
                    out.append(f"{path}: missing {k}")
            props = schema.get("properties", {})
            extra = schema.get("additionalProperties", True)
            for k, v in value.items():
                if k in props:
                    self.errors(v, props[k], doc_name, f"{path}.{k}", out, limit)
                elif extra is False:
                    out.append(f"{path}: unexpected property {k}")
                elif isinstance(extra, dict):
                    self.errors(v, extra, doc_name, f"{path}.{k}", out, limit)
        if isinstance(value, list):
            if len(value) < schema.get("minItems", 0):
                out.append(f"{path}: fewer than {schema['minItems']} items")
            if "items" in schema:
                for i, v in enumerate(value):
                    self.errors(v, schema["items"], doc_name, f"{path}[{i}]", out, limit)
                    if len(out) >= limit:
                        break
        return out

def letter_consistency_errors(d):
    """What JSON Schema cannot say: counts, unique keys and token ids, the entry's initial letter."""
    errs = []
    entries = d.get("entries", [])
    if d.get("entryCount") != len(entries):
        errs.append(f"entryCount {d.get('entryCount')} != {len(entries)} entries")
    total = sum(len(e.get("occurrences", [])) for e in entries)
    if d.get("totalOccurrences") != total:
        errs.append(f"totalOccurrences {d.get('totalOccurrences')} != {total}")
    keys, tokens = set(), set()
    for e in entries:
        key = (e.get("strongNumber"), e.get("lexiconEntryId"))
        if key in keys:
            errs.append(f"duplicate entry {key}")
        keys.add(key)
        if e.get("occurrenceCount") != len(e.get("occurrences", [])):
            errs.append(f"{key}: occurrenceCount != len(occurrences)")
        if consonants(e.get("headword", ""))[:1] != d.get("letter"):
            errs.append(f"{key}: headword does not start with {d.get('letter')}")
        for o in e.get("occurrences", []):
            if o.get("tokenId") in tokens:
                errs.append(f"duplicate tokenId {o.get('tokenId')}")
            tokens.add(o.get("tokenId"))
    if d.get("summary") != letter_summary(entries):
        errs.append("summary differs from the entries")
    return errs

def validate_all(alphabet=None, schema_dir=SCHEMA_DIR):
    """-> {file: [errors]} for the 22 letter files and the manifest."""
    alphabet = Path(alphabet or ROOT / "data" / "alphabet")
    v = SchemaValidator(schema_dir)
    out = {}
    for letter in LETTERS:
        d = read_json(alphabet / f"{letter}.json")
        out[f"{letter}.json"] = v.errors(d, v.load("letter.schema.json"), "letter.schema.json") + letter_consistency_errors(d)
    m = read_json(alphabet / "manifest.json")
    errs = v.errors(m, v.load("manifest.schema.json"), "manifest.schema.json")
    for x in m.get("letters", []):
        d = read_json(alphabet / f"{x['letter']}.json")
        if (x["entryCount"], x["occurrenceCount"]) != (d["entryCount"], d["totalOccurrences"]):
            errs.append(f"manifest counts for {x['letter']} differ from the letter file")
    if (m.get("totalEntries"), m.get("totalOccurrences")) != (sum(x["entryCount"] for x in m["letters"]),
                                                               sum(x["occurrenceCount"] for x in m["letters"])):
        errs.append("manifest totals differ from its letters")
    out["manifest.json"] = errs
    return out

def cmd_validate(args):
    res = validate_all()
    bad = {k: v for k, v in res.items() if v}
    for name, errs in bad.items():
        log(f"{name}: {len(errs)} errors, e.g. {errs[0]}")
    log(f"validate: {len(res) - len(bad)}/{len(res)} files match schemas/*.json and the consistency checks")
    return 1 if bad else 0

# ------------------------------------------------------------------ status

def cmd_status(args):
    alphabet = ROOT / "data" / "alphabet"
    rows, totals = [], Counter()
    for letter in LETTERS:
        d = read_json(alphabet / f"{letter}.json")
        s = letter_summary(d["entries"])
        occ = sum(len(e["occurrences"]) for e in d["entries"])
        ai = sum(1 for e in d["entries"] if e.get("definitionReviewStatus") == "ai-decided")
        totals["aiDecided"] += ai
        rows.append((letter, s["entries"], occ, s["withDefinitionHe"], s["strongSourceChecked"], s["bdbSourceChecked"],
                     s["occurrenceCountChecked"], ai, s["editoriallyApproved"], d.get("status", "-")))
        for k, v in s.items():
            totals[k] += v
        totals["occurrences"] += occ
    lines = ["| אות | ערכים | היקרויות | פירוש עברי | Strong נבדק | BDB נבדק | טוקנים נבדקו | הוכרע ע״י Claude | מאושר עריכתית | סטטוס |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    lines += [f"| {r[0]} | {r[1]} | {r[2]:,} | {r[3]} | {r[4]} | {r[5]} | {r[6]} | {r[7]} | {r[8]} | {r[9]} |" for r in rows]
    lines.append(f"| **סה״כ** | **{totals['entries']:,}** | **{totals['occurrences']:,}** | **{totals['withDefinitionHe']}** | "
                 f"**{totals['strongSourceChecked']}** | **{totals['bdbSourceChecked']}** | **{totals['occurrenceCountChecked']}** | "
                 f"**{totals['aiDecided']}** | **{totals['editoriallyApproved']}** | |")
    table = "\n".join(lines)
    if args.write:
        from datetime import date
        doc = (f"# מצב 22 האותיות\n\nנוצר אוטומטית על ידי `python3 scripts/concordance.py status --write` "
               f"({date.today().isoformat()}). אין לערוך ידנית.\n\n{table}\n")
        changed = Path(args.write).write_text(doc, encoding="utf-8")
        log(f"wrote {args.write}")
    else:
        log(table)

# -------------------------------------------------------------------- main

# ------------------------------------------------------------- site build
# docs/index.html used to fetch whole letter files (א is 26 MB). The site now loads a small
# per-letter index first and an entry's shard only when the entry is selected.
# data/alphabet/*.json stays the canonical source; this output is generated (pages.yml).

SITE_INDEX_FIELDS = ("strongNumber", "lexiconEntryId", "headword", "joinMethod", "occurrenceCount",
                     "definitionHe", "definitionEn", "definitionReviewStatus", "definitionConfidence", "definitionNote")
SITE_LETTER_FIELDS = ("letter", "status", "tokenPositionSemantics", "entryCount", "totalOccurrences", "summary")

def site_shard_name(e):
    return f"{e['strongNumber']}-{e['lexiconEntryId']}.json"

def site_excerpts(e):
    oe = e.get("definitionOriginalEnglish") or {}
    out = {}
    if oe.get("strong"):
        out["strong"] = {k: oe["strong"].get(k, "") for k in ("source", "meaning", "usage", "entryId")}
    if oe.get("bdb"):
        out["bdb"] = {"entryId": oe["bdb"].get("entryId", ""), "text": xml_plain(oe["bdb"].get("entryBodyXml", ""))}
    return out

SITE_LEXICON_FIELDS = ("language", "partOfSpeech", "gender", "root", "stems", "senses", "phrases", "notes")

def site_lexicon(lexicon_dir, letter, headwords):
    """The extended entries of one letter (data/lexicon/json, docs/LEXICON_FORMAT.md) for the shards; {} when not built."""
    path = Path(lexicon_dir) / f"{letter}.json" if lexicon_dir else None
    if not path or not path.exists():
        return {}
    out = {}
    for x in read_json(path)["entries"]:
        row = {k: x[k] for k in SITE_LEXICON_FIELDS if x.get(k)}
        row["related"] = [dict(r, headword=headwords.get((r["strongNumber"], r["lexiconEntryId"]), "")) for r in x["related"]]
        out[(x["strongNumber"], x["lexiconEntryId"])] = row
    return out

def build_site(alphabet_dir, out_dir, lexicon_dir=None):
    out_dir = Path(out_dir)
    totals = Counter()
    headwords = {}
    if lexicon_dir:
        for letter in LETTERS:
            headwords.update({(e["strongNumber"], e["lexiconEntryId"]): e["headword"]
                              for e in read_json(Path(alphabet_dir) / f"{letter}.json")["entries"]})
    for letter in LETTERS:
        d = read_json(Path(alphabet_dir) / f"{letter}.json")
        ldir = out_dir / letter
        ldir.mkdir(parents=True, exist_ok=True)
        wanted = set()
        lexicon = site_lexicon(lexicon_dir, letter, headwords)
        index = {k: d[k] for k in SITE_LETTER_FIELDS if k in d}
        index["entries"] = []
        for e in d["entries"]:
            row = {k: e[k] for k in SITE_INDEX_FIELDS if k in e}
            if (e.get("definitionSource") or {}).get("strongUrl"):
                row["definitionSource"] = {"strongUrl": e["definitionSource"]["strongUrl"]}
            ai = (e.get("definitionVerification") or {}).get("aiDecision")
            if ai:
                row["aiDecision"] = {k: ai[k] for k in ("decision", "at", "sources", "note") if k in ai}
            row["shard"] = site_shard_name(e)
            index["entries"].append(row)
            shard = {"strongNumber": e["strongNumber"], "lexiconEntryId": e["lexiconEntryId"],
                     "occurrences": e.get("occurrences") or [], "excerpts": site_excerpts(e)}
            if e.get("qereVariants"):
                shard["qereVariants"] = e["qereVariants"]
            extended = lexicon.get((e["strongNumber"], e["lexiconEntryId"]))
            if extended:
                shard["lexicon"] = extended
                totals["extended"] += 1
            wanted.add(row["shard"])
            totals["shardBytes"] += len(write_compact(ldir / row["shard"], shard))
        totals["indexBytes"] += len(write_compact(ldir / "index.json", index))
        for stale in ldir.glob("*.json"):
            if stale.name != "index.json" and stale.name not in wanted:
                stale.unlink()
        totals["entries"] += len(d["entries"])
        totals["maxIndexBytes"] = max(totals["maxIndexBytes"], (ldir / "index.json").stat().st_size)
    return totals

def write_compact(path, obj):
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    path = Path(path)
    if not (path.exists() and path.read_text(encoding="utf-8") == text):
        path.write_text(text, encoding="utf-8")
    return text.encode("utf-8")

def cmd_build_site(args):
    t = build_site(ROOT / "data" / "alphabet", args.out, ROOT / "data" / "lexicon" / "json")
    log(f"{args.out}: 22 letter indexes ({t['indexBytes'] / 1e6:.2f} MB, largest {t['maxIndexBytes'] / 1e3:.0f} KB), "
        f"{t['entries']} entry shards ({t['shardBytes'] / 1e6:.2f} MB), {t['extended']} with an extended entry")

# ----------------------------------------------------------- app export
DEFAULT_APP_TEXT = Path.home() / "AndroidStudioProjects/BibleContestMultiPlatformApp/shared/src/commonMain/moko-resources/assets/allChapters"

def cmd_export_app(args):
    p = paths(args.build)
    if not p["tokens"].exists():
        log(f"missing {p['tokens']}; run fetch-sources and import first"); return 2
    s = app_export.export_app(ROOT / "data" / "alphabet", p["tokens"], args.app_text, args.out)
    log(f"{s['dir']}: {s['entries']} entries, {s['occurrences']} placed occurrences "
        f"({s['unplaced']} not in the app text, {s['joinedSameEntry']} joined into one app word)")
    for name, f in s["files"].items():
        log(f"  {name}: {f['bytes'] / 1e6:.2f} MB ({f['gzipBytes'] / 1e6:.2f} MB gzip)")

def cmd_export_app_lexicon(args):
    """The extended entries for a future app version: build/app/lexicon.json. Never touches app/v1."""
    p = paths(args.build)
    if not p["tokens"].exists():
        log(f"missing {p['tokens']}; run fetch-sources and import first"); return 2
    s = app_export.export_lexicon(ROOT / "data" / "lexicon" / "json", ROOT / "data" / "alphabet", p["tokens"], args.app_text, args.out)
    log(f"{args.out}/lexicon.json: {s['entries']} entries, {s['senses']} senses, {s['bytes'] / 1e6:.2f} MB "
        f"({s['gzipBytes'] / 1e6:.2f} MB gzip); {s['unplacedVerses']} cited verses are not in the app's text")

def cmd_publish_app(args):
    """export-app, then put entries.json under app/v1/ with the next dataVersion (see docs/APP_EXPORT.md)."""
    rc = cmd_export_app(args)
    if rc:
        return rc
    r = app_export.publish_app(args.out, ROOT / app_export.PUBLISH_DIR)
    if not r["changed"]:
        log(f"{app_export.PUBLISH_DIR}: unchanged, still dataVersion {r['dataVersion']}; nothing to publish")
        return 0
    app_export.verify_published(ROOT / app_export.PUBLISH_DIR)
    log(f"{app_export.PUBLISH_DIR}: dataVersion {r['dataVersion']}. Commit and push it; GitHub Pages serves it to the app.")
    log(f"  to bundle it in the app, copy {args.out}/entries.json and {args.out}/occurrences.bin")

def cmd_check_app_text(args):
    p = paths(args.build)
    if not p["tokens"].exists():
        log(f"missing {p['tokens']}; run fetch-sources and import first"); return 2
    r = app_export.check_alignment(p["tokens"], args.app_text)
    write_json_if_changed(p["reports"] / "app-alignment.json", r)
    log(f"tokens mapped onto the app text: {r['mapped']}/{r['tokens']} ({r['mappedPct']}%)")
    for kind, n in r["kinds"].items():
        log(f"  {kind}: {n}")
    log(f"  verses only in app: {len(r['verses']['onlyInApp'])}, only in MorphHB: {len(r['verses']['onlyInMorphhb'])}")
    log(f"report: {p['reports'] / 'app-alignment.json'}")
    if r["verseCountMismatches"]:
        log(f"  verse counts differ from verses_per_chapter.csv: {r['verseCountMismatches'][:5]}")
    failed = bool(r["verseCountMismatches"]) or r["mappedPct"] < app_export.MIN_MAPPED_PCT
    return 1 if args.strict and failed else 0

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=str(ROOT / "build"), help="cache/report directory (gitignored)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch-sources").set_defaults(fn=cmd_fetch_sources)
    s = sub.add_parser("import"); s.add_argument("--force", action="store_true"); s.set_defaults(fn=cmd_import)
    for name, fn in (("generate", cmd_generate), ("audit", cmd_audit)):
        s = sub.add_parser(name)
        s.add_argument("--letter", action="append", help="Hebrew letter (repeatable)")
        s.add_argument("--all", action="store_true")
        if name == "generate":
            g = s.add_mutually_exclusive_group()
            g.add_argument("--dry-run", action="store_true", help="report the delta only (default)")
            g.add_argument("--write", action="store_true", help="write data/alphabet files")
        s.set_defaults(fn=fn)
    s = sub.add_parser("worksheet", help="compact TSV per entry: the only input for writing glosses")
    s.add_argument("--letter", required=True); s.add_argument("--width", type=int, default=140)
    s.add_argument("--bdb-width", type=int, default=200); s.set_defaults(fn=cmd_worksheet)
    s = sub.add_parser("enrich", help="join drafts with Strong/BDB excerpts and fill definition fields")
    s.add_argument("--letter", required=True); s.add_argument("--drafts", required=True); s.set_defaults(fn=cmd_enrich)
    s = sub.add_parser("lint", help="report missing/circular/too-long glosses")
    s.add_argument("--letter", required=True); s.add_argument("--max", type=int, default=40); s.set_defaults(fn=cmd_lint)
    s = sub.add_parser("status"); s.add_argument("--write", metavar="PATH"); s.set_defaults(fn=cmd_status)
    s = sub.add_parser("validate", help="check letter files and the manifest against schemas/*.json")
    s.set_defaults(fn=cmd_validate)
    s = sub.add_parser("review-sheet", help="reviews/<letter>.md: the editor's decision sheet")
    s.add_argument("--letter", required=True); s.add_argument("--out"); s.set_defaults(fn=cmd_review_sheet)
    s = sub.add_parser("decisions-from-sheet", help="filled review sheet -> reviews/<letter>-decisions.txt")
    s.add_argument("--letter", required=True); s.add_argument("--sheet"); s.add_argument("--out")
    s.set_defaults(fn=cmd_decisions_from_sheet)
    s = sub.add_parser("ai-decide", help="apply Claude's researched decisions (labelled as AI, never editorial approval)")
    s.add_argument("--letter", required=True); s.add_argument("--decisions", required=True)
    s.add_argument("--date"); s.add_argument("--drafts"); s.set_defaults(fn=cmd_ai_decide)
    s = sub.add_parser("approve", help="apply an editor's decisions file (the only way to approve)")
    s.add_argument("--letter", required=True); s.add_argument("--decisions", required=True)
    s.add_argument("--reviewer", required=True, help="name of the editor who made the decisions")
    s.add_argument("--date", help="ISO date of the review (default today)")
    s.add_argument("--drafts", help="drafts file to keep in step with edits (default data/drafts/<letter>.txt)")
    s.add_argument("--strict", action="store_true", help="write nothing if any decision is refused")
    s.set_defaults(fn=cmd_approve)
    s = sub.add_parser("build-site", help="small per-letter indexes + per-entry shards for docs/index.html")
    s.add_argument("--out", default=str(ROOT / "data" / "site")); s.set_defaults(fn=cmd_build_site)
    s = sub.add_parser("export-app", help="write entries.json + occurrences.bin for the app")
    s.add_argument("--out", default=str(ROOT / "build" / "app"), help="output directory")
    s.add_argument("--app-text", default=str(DEFAULT_APP_TEXT), help="the app's allChapters directory")
    s.set_defaults(fn=cmd_export_app)
    s = sub.add_parser("export-app-lexicon", help="write lexicon.json (the extended entries) for a future app version")
    s.add_argument("--out", default=str(ROOT / "build" / "app"), help="output directory")
    s.add_argument("--app-text", default=str(DEFAULT_APP_TEXT), help="the app's allChapters directory")
    s.set_defaults(fn=cmd_export_app_lexicon)
    s = sub.add_parser("publish-app", help="export-app, then app/v1/{entries,manifest}.json with the next dataVersion")
    s.add_argument("--out", default=str(ROOT / "build" / "app"), help="export directory")
    s.add_argument("--app-text", default=str(DEFAULT_APP_TEXT), help="the app's allChapters directory")
    s.set_defaults(fn=cmd_publish_app)
    s = sub.add_parser("check-app-text", help="check tokenPositions against the app's Bible text")
    s.add_argument("--app-text", default=str(DEFAULT_APP_TEXT), help="the app's allChapters directory")
    s.add_argument("--strict", action="store_true", help="exit 1 if verse counts differ from the app's csv or too few tokens map"); s.set_defaults(fn=cmd_check_app_text)
    args = ap.parse_args(argv)
    return args.fn(args) or 0

if __name__ == "__main__":
    sys.exit(main())
