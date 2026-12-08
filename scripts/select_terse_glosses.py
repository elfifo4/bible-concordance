"""List terse glosses in ו ה ל ט ז כ for rewriting (task of 2026-12-08).

Writes build/worksheets/<letter>-rewrite.tsv: the worksheet columns plus the
current gloss and the reasons (short <25 chars, bare name/epithet phrase,
proper name without book/role context, uncertain without a hedge word).
"""
import json, re, sys, csv
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.concordance import HEDGES, entry_pos
BOOKS = ["בראשית","שמות","ויקרא","במדבר","דברים","יהושע","שופטים","שמואל","מלכים","ישעיה","ירמיה","יחזקאל","הושע","יואל","עמוס","עובדיה","יונה","מיכה","נחום","חבקוק","צפניה","חגי","זכריה","מלאכי","תהלים","תהילים","משלי","איוב","שיר השירים","רות","איכה","קהלת","אסתר","דניאל","עזרא","נחמיה","דברי הימים","בבראשית","בשמות","בויקרא","בבמדבר","בדברים","ביהושע","בשופטים","בשמואל","במלכים","בישעיה","בירמיה","ביחזקאל","בעזרא","בנחמיה","בדברי"]
ROLE = r"(בן |בת |בני |אבי|אחי|אשת|אם |מלך|מלכת|כהן|לוי|נביא|שבט|משפחת|צאצא|ראש |שר |עיר|נחל|הר |ארץ|אזור|מקום ב|בארץ|ביהודה|בבנימין|באפרים|במואב|בגלעד|בגליל|באדום|אדומי|עם |גבור|שופט|אחד מ|מבני|מגבורי|שוער|משורר|נתין|אלוה|אל |פסל|ספר|חודש|נהר|מעיין|בית )"
BARE = re.compile(r"^(שם (אדם|מקום|איש|אשה|עיר)|כינוי[^.]*)\.?$")
def reasons(e, gloss):
    r = []
    if len(gloss) < 25: r.append("short")
    if BARE.match(gloss.strip()): r.append("bare")
    if "Np" in entry_pos(e) and not any(b in gloss for b in BOOKS) and "״" not in gloss and not re.search(ROLE, gloss + " "):
        r.append("name-no-context")
    if e.get("definitionConfidence") == "uncertain" and not any(h in gloss for h in HEDGES): r.append("uncertain-unhedged")
    return r
total = {}
for L in "והלטזכ":
    d = json.loads((ROOT/"data/alphabet"/f"{L}.json").read_text())
    ws = {}
    with open(ROOT/"build/worksheets"/f"{L}.tsv", encoding="utf-8") as f:
        rows = list(csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    hdr = rows[0]; ws = {(r[0], r[1]): r for r in rows[1:]}
    out = ["\t".join(hdr + ["oldGloss", "reasons"])]
    for e in d["entries"]:
        g = e.get("definitionHe", "")
        rs = reasons(e, g)
        if rs:
            out.append("\t".join(ws[(e["strongNumber"], e["lexiconEntryId"])] + [g, ",".join(rs)]))
    (ROOT/"build/worksheets"/f"{L}-rewrite.tsv").write_text("\n".join(out) + "\n", encoding="utf-8")
    total[L] = len(out) - 1
print(total, sum(total.values()))
