# איך ממשיכים

המצב והתוצאות: [docs/LEXICON_REPORT.md](../../docs/LEXICON_REPORT.md). שתי הביקורות הושלמו לכל 9,241 הערכים, והפירושים הוחלו על `data/drafts` ו-`data/alphabet`. `app/v1` לא השתנה.

1. **סיבוב שלישי:** 145 הערכים שב-`flagged.tsv`. `python3 scripts/lexicon.py dossier2 --flagged` בונה את התיקים; אחרי השיפוט `check2`, `collect2 --again`, ואז `apply`, `build`, `report`.
2. **מדגם לפני ואחרי:** `python3 scripts/quality_sample.py sample`, שני שופטים לכל גיליון, `quality_sample.py score`.
3. **שיוך משמעויות** לדבר (1697|cqm), שוב (7725|mlk), קודש (6944|ldt), עין (5869|jio), קרא (7121|lln): `senses.py tasks`, שני מסווגים לפי `sense-pilot/annotator-instructions.md`, `score`, ואז `judge`.
4. **הכרעות בעל הפרויקט:** `open-questions.md`.
