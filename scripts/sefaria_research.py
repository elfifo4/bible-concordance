#!/usr/bin/env python3
"""Research dossiers for deciding glosses (task of 2026-12-08, the owner's delegation).

Script-first: for every entry of a letter, fetch from Sefaria (cached under build/sefaria/)
the BDB Augmented Strong sense list for its Strong number, Jastrow for Aramaic entries, and,
for the entries that need judgment, the classic commentators on its verses (Rashi, Radak,
Ibn Ezra, Metzudat Zion, Metzudat David, Ralbag, Malbim, Steinsaltz), keeping only the
comment segments that mention the word. Writes:
  build/research/<letter>.jsonl          one record per entry (everything fetched)
  build/research/<letter>-all.txt        one compact line per entry (gloss vs sources)
  build/research/<letter>-dossier.txt    full dossiers for flagged entries only
Flagged: at most 3 occurrences, proper names, Aramaic, uncertain/disputed, or no Sefaria sense.

  python3 scripts/sefaria_research.py --letter ה [--max-verses 2]
"""
import argparse, hashlib, json, re, sys, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.concordance import read_json, letter_path, entry_pos, consonants  # noqa: E402

CACHE = ROOT / "build" / "sefaria"
OUT = ROOT / "build" / "research"
API = "https://www.sefaria.org/api/"
BOOKS = {"Gen": "Genesis", "Exod": "Exodus", "Lev": "Leviticus", "Num": "Numbers", "Deut": "Deuteronomy",
         "Josh": "Joshua", "Judg": "Judges", "Ruth": "Ruth", "1Sam": "I Samuel", "2Sam": "II Samuel",
         "1Kgs": "I Kings", "2Kgs": "II Kings", "1Chr": "I Chronicles", "2Chr": "II Chronicles", "Ezra": "Ezra",
         "Neh": "Nehemiah", "Esth": "Esther", "Job": "Job", "Ps": "Psalms", "Prov": "Proverbs",
         "Eccl": "Ecclesiastes", "Song": "Song of Songs", "Isa": "Isaiah", "Jer": "Jeremiah", "Lam": "Lamentations",
         "Ezek": "Ezekiel", "Dan": "Daniel", "Hos": "Hosea", "Joel": "Joel", "Amos": "Amos", "Obad": "Obadiah",
         "Jonah": "Jonah", "Mic": "Micah", "Nah": "Nahum", "Hab": "Habakkuk", "Zeph": "Zephaniah", "Hag": "Haggai",
         "Zech": "Zechariah", "Mal": "Malachi"}
COMMENTATORS = ("Rashi", "Radak", "Ibn Ezra", "Metzudat Zion", "Metzudat David", "Ralbag", "Malbim", "Steinsaltz")
TAG = re.compile(r"<[^>]+>")

def get(url):
    f = CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".json")
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bible-concordance-research/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
            break
        except Exception:
            if attempt == 2:
                return None
            time.sleep(2 * (attempt + 1))
    f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    time.sleep(0.15)
    return data

def plain(html):
    return re.sub(r"\s+", " ", TAG.sub("", html or "")).strip()

def flat(x):
    return " ".join(flat(i) for i in x) if isinstance(x, list) else (x or "")

def senses(content):
    out = []
    for s in (content or {}).get("senses", []):
        d = plain(s.get("definition", ""))
        if d:
            out.append(d)
        out += senses(s)
    return out

def sefaria_ref(verse_id):
    """Sefaria divides three places differently: the two Decalogues (four commandments in one verse) and Num 25:19."""
    b, c, v = verse_id.split("."); n = int(v)
    if (b, c) == ("Num", "25") and n == 19: c, n = "26", 1
    if (b, c) in (("Exod", "20"), ("Deut", "5")):
        first = 13 if b == "Exod" else 17                # "You shall not murder"; the next three share its verse
        n = n if n < first else first if n < first + 4 else n - 3
    return f"{BOOKS[b]} {c}:{n}"

def unpointed(w):
    return "".join(ch for ch in unicodedata.normalize("NFD", w) if "א" <= ch <= "ת" or ch == " ")

def lexicon(entry, aramaic):
    word = unpointed(entry["headword"]).replace(" ", "")
    data = get(API + "words/" + urllib.parse.quote(word)) or []
    bdb = [" / ".join(senses(e.get("content"))) for e in data
           if e.get("parent_lexicon") == "BDB Augmented Strong" and str(e.get("strong_number")) == entry["strongNumber"]]
    jastrow = [plain(" ".join(senses(e.get("content"))))[:300] for e in data
               if aramaic and e.get("parent_lexicon") == "Jastrow Dictionary"][:2]
    return bdb, jastrow

def commentary(entry, max_verses):
    stem = consonants(entry["headword"])
    stem = stem[:-1] if len(stem) > 3 and stem[-1] in "הת" else stem
    out, seen = [], set()
    for o in entry["occurrences"]:
        if o["verseId"] in seen or len(seen) >= max_verses:
            continue
        seen.add(o["verseId"])
        links = get(API + "links/" + urllib.parse.quote(sefaria_ref(o["verseId"]).replace(" ", "_")) + "?with_text=1") or []
        for l in links if isinstance(links, list) else []:
            who = (l.get("collectiveTitle") or {}).get("en", "")
            if l.get("category") != "Commentary" or who not in COMMENTATORS:
                continue
            text = plain(flat(l.get("he")))
            if stem and stem in unpointed(text).replace(" ", ""):
                i = unpointed(text).find(stem[:3])
                out.append(f"{who} {o['verseId']}: {text[max(0, i - 60):i + 240]}")
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--letter", required=True)
    ap.add_argument("--max-verses", type=int, default=2)
    args = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
    d = read_json(letter_path(args.letter))
    recs, lines, dossier, flagged = [], [], [], 0
    for e in d["entries"]:
        pos = entry_pos(e)
        aramaic = pos.startswith("A:")
        bdb, jastrow = lexicon(e, aramaic)
        flag = (len(e["occurrences"]) <= 3 or "Np" in pos or aramaic or not bdb
                or e.get("definitionConfidence") in ("uncertain", "disputed"))
        comm = commentary(e, args.max_verses) if flag else []
        strong = (e.get("definitionOriginalEnglish") or {}).get("strong") or {}
        rec = {"strongNumber": e["strongNumber"], "lexiconEntryId": e["lexiconEntryId"], "headword": e["headword"],
               "pos": pos, "count": len(e["occurrences"]), "verses": [o["verseId"] for o in e["occurrences"][:4]],
               "gloss": e.get("definitionHe", ""), "strong": strong.get("meaning", ""), "sefariaBdb": bdb,
               "jastrow": jastrow, "commentary": comm, "flagged": flag}
        recs.append(rec)
        lines.append(f"{rec['strongNumber']}|{rec['lexiconEntryId']}|{rec['headword']}|{pos}|{rec['count']}|"
                     f"{(bdb[0] if bdb else '-')[:110]}|{rec['gloss']}")
        if flag:
            flagged += 1
            dossier.append("\n".join([f"## {rec['strongNumber']}|{rec['lexiconEntryId']}|{rec['headword']}|{pos}|{rec['count']}|{' '.join(rec['verses'])}",
                                      f"gloss: {rec['gloss']}", f"strong: {rec['strong'][:200]}",
                                      f"bdb(sefaria): {' || '.join(bdb)[:400] or '-'}"]
                                     + [f"jastrow: {j}" for j in jastrow] + [f"  {c}" for c in comm[:6]]))
    (OUT / f"{args.letter}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
    (OUT / f"{args.letter}-all.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / f"{args.letter}-dossier.txt").write_text("\n\n".join(dossier) + "\n", encoding="utf-8")
    print(f"{args.letter}: {len(recs)} entries, {flagged} flagged, "
          f"{sum(1 for r in recs if r['sefariaBdb'])} with a Sefaria BDB sense, "
          f"{sum(len(r['commentary']) for r in recs)} commentary snippets -> build/research/{args.letter}-*.txt")

if __name__ == "__main__":
    main()
