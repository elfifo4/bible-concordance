# Bible Concordance | קונקורדנציה לתנ״ך

🌐 **האתר (GitHub Pages):** https://elfifo4.github.io/bible-concordance/

The site loads small generated files, not the letter files: `pages.yml` runs `python3 scripts/concordance.py build-site --out _site/data/site`, which writes a per-letter index (no occurrences, no XML excerpts) and one occurrence shard per entry. To preview locally, copy `docs/index.html` and `data/alphabet` into a folder and run `build-site --out <folder>/data/site` (Pages layout).

An open, Hebrew-first concordance of the Hebrew Bible, designed for precise word lookup, grammatical analysis, and navigation to every occurrence in the biblical text.

> **Status (2026-11-25):** all 22 letters are generated from the pinned MorphHB and HebrewLexicon revisions (9,241 entries, 299,536 occurrences); every entry has a Hebrew gloss draft with byte-exact Strong and BDB excerpts, and every occurrence is audited against the source. **No entry is editorially approved yet.** Per-letter status: [docs/STATUS.md](docs/STATUS.md). Tooling: `scripts/concordance.py` (see `python3 scripts/concordance.py --help`). Editorial approval goes only through `review-sheet` → `approve`; see [docs/EDITORIAL_REVIEW.md](docs/EDITORIAL_REVIEW.md).
>
> **מצב (25.11.2026):** כל 22 האותיות נוצרו מגרסאות המקור המקובעות; לכל ערך טיוטת פירוש עברי וקטעי Strong ו-BDB מאומתים. **אף ערך טרם אושר עריכתית.**
>
> **סבב 2 (28–29.12.2026):** כל הערכים נבדקו מחדש מול BDB המלא, Strong, הפסוקים והמפרשים, ונוסף ערך מילוני מורחב עם משמעויות ממוספרות. זו ביקורת של Claude (AI) ולא של עורך אנושי. דוח: [docs/LEXICON_REPORT.md](docs/LEXICON_REPORT.md) · מספרים: [docs/LEXICON_PROGRESS.md](docs/LEXICON_PROGRESS.md).

## מטרת הפרויקט

יצירת קונקורדנציה דיגיטלית לתנ״ך, עם ממשק עברי ומאגר נתונים פתוח וניתן לשימוש חוזר.

המערכת מיועדת לאפשר:
- עיון בערכים מילוניים לפי אותיות א׳–ת׳, לרבות מילים נפוצות, שמות פרטיים ושורשים.
- הצגת **צורת יסוד מילונית** גם כאשר המילה מופיעה במקרא רק בצורת נטייה או רבים.
- הגדרות **בעברית**, מחולקות למשמעויות נפרדות.
- הצגת כל ההיקרויות של כל ערך, עם הפניה מדויקת לספר, פרק, פסוק ומיקום המילה.
- שיוך כל היקרות למשמעות המתאימה לה בהקשר הפסוק, ככל שניתן לקבוע זאת.
- מידע מורפולוגי ודקדוקי, חיפוש לפי ערך, שורש וצורה מנוקדת או בלתי מנוקדת.
- שימוש באותם נתונים באתר ובאפליקציות, לרבות שמירה מקומית לעבודה ללא אינטרנט.

## עקרונות מידול

1. **ערך מילוני אינו שורש:** צורת היסוד (lemma/headword) והשורש (root) נשמרים בנפרד.
2. **נטיות אינן ערכים עצמאיים בהכרח:** תחיליות כגון ו׳ החיבור, ה׳ הידיעה וסיומות נטייה מקושרות לערך היסוד.
3. **הבחנה בין משמעויות:** לכל ערך יכולות להיות מספר משמעויות (`senses`); כל היקרות יכולה להצביע על `senseId` מסוים.
4. **אי־ודאות מתועדת:** כאשר לא ניתן לקבוע משמעות בביטחון, `senseId` יכול להיות `null`; סיווג אוטומטי אינו שקול לאימות אנושי.
5. **ללא שכפול טקסט:** פסוקים, ערכים והיקרויות נשמרים במבנים נפרדים עם מזהים יציבים.
6. **ייחוס מקורות ובקרה:** יש לתעד את מקור הנתונים, שיטת הסיווג וסטטוס הבדיקה.

## מקורות נתונים מוצעים

- [Open Scriptures MorphHB](https://github.com/openscriptures/morphhb) — טקסט עברי של התנ״ך ומידע מורפולוגי.
- [Open Scriptures Hebrew Lexicon](https://github.com/openscriptures/HebrewLexicon) — נתונים מילוניים וקישורים למערכות כגון Strong ו־BDB.

**חשוב:** יש לבדוק את הרישיונות של כל מקור ושל כל רכיב נתונים לפני ייבוא או הפצה. הגדרות בעברית ייכתבו באופן מקורי או יילקחו ממקורות בעלי רישיון מתאים; אין להעתיק הגדרות מוגנות מקונקורדנציות מסחריות.

## מבנה הנתונים בפועל

```text
data/alphabet/<אות>.json   # 22 קובצי אות: ערכים, היקרויות כתובות, קרי, פירוש ומקורות (המקור הקנוני)
data/alphabet/manifest.json, unresolved.json
data/drafts/<אות>.txt      # הפירוש התמציתי בעברית: strong|lexId|פירוש
data/lexicon/<אות>.txt     # הערך המורחב: משמעויות ממוספרות, בניינים, צירופים, מחלוקות ומקורות (docs/LEXICON_FORMAT.md)
data/headword-corrections.tsv  # 99 צורות יסוד שנוקדו לפי הטקסט ולא לפי רשימת המקור, עם פסוק לכל אחת
data/lexicon/json/         # אותו ערך כ-JSON, תוצר של scripts/lexicon.py build
data/senses/               # פיילוט: איזו משמעות יש לכל היקרות, ב-21 מילים (docs/SENSE_PILOT.md)
reviews/                   # גיליונות וקובצי הכרעה עריכתית (docs/EDITORIAL_REVIEW.md)
schemas/                   # JSON Schema של הפורמט בפועל: letter, entry, occurrence, manifest
scripts/concordance.py     # ה-CLI הראשי לכל 22 האותיות
scripts/lexicon.py         # הביקורת המילונית והערך המורחב; bdb_full.py מביא את BDB המלא
docs/index.html            # האתר; טוען אינדקס אות קטן ורסיס היקרויות לכל ערך (build-site)
```

ערך (`schemas/entry.schema.json`): `strongNumber`, `lexiconEntryId` (מזהה LexicalIndex, מבחין בין הומוגרפים), `headword`, `occurrences[]` (כל מילה כתובה ב-MorphHB: `tokenId`, `verseId`, `tokenPosition`, `form`, `readingType` standard/ketiv, `lemmaRaw`, `morphRaw`, `source`), `qereVariants[]` (קריאות קרי, אינן היקרויות), ושדות `definition*`: הפירוש העברי, קטעי Strong ו-BDB המקוריים, ודאות ומצב ביקורת. פירוט: [docs/DATA_MODEL.md](docs/DATA_MODEL.md).

פקודות ה-CLI העיקריות:

```text
fetch-sources, import        מקורות מקובעים -> build/tokens-<rev>.jsonl + build/qere-<rev>.jsonl
generate --all [--write]      בניית קובצי האותיות (שומר פירושים קיימים)
worksheet, enrich, lint       כתיבת פירושים וצירופם לקטעי Strong/BDB
audit --all                   השוואת כל היקרות, קטע מילוני וקרי למקור, ו-validate מול schemas/
validate                      בדיקת הקבצים מול schemas/*.json והספירות
review-sheet, decisions-from-sheet, approve   הכרעה עריכתית
status --write docs/STATUS.md, build-site, export-app, export-app-lexicon, check-app-text
```

הבדיקות רצות מקומית: `python3 -m unittest discover -s tests` ו-`for t in tests/*.test.cjs; do node $t; done`. `.github/workflows/tests.yml` משחזר אותן מהמקורות המקובעים בהפעלה ידנית בלבד; `pages.yml` מפרסם את האתר.

## אחסון והפצה

ה־GitHub repository הוא מקור האמת של הנתונים והקוד. בשלב ראשון אפשר להפיץ קובצי JSON סטטיים ישירות ממנו, תוך שימוש בגרסאות קבועות ובמטמון מקומי באפליקציה. אם בעתיד יהיה צורך, ניתן להעביר את קובצי ההפצה לאחסון סטטי או CDN ייעודי ללא שינוי עקרוני במודל הנתונים.

**ייצוא לאפליקציה:** `python3 scripts/concordance.py export-app` כותב שני קבצים קטנים (כ-2 MB, כ-1 MB דחוס) שאפליקציית "הראשון בחידון" מצרפת ועובדת איתם בלי אינטרנט, במיקומי המילים של טקסט התנ״ך שלה עצמה. פירוט: [docs/APP_EXPORT.md](docs/APP_EXPORT.md).

רשימות ארוכות יוצגו באמצעות גלילה וירטואלית; היקרויות רבות יוצגו בהדרגה (pagination בצד הלקוח בשלב ראשון).

## אבני דרך

1. ~~הגדרת JSON Schema ומזהים יציבים.~~ (schemas/ מתארים את הפורמט בפועל; `validate`)
2. בדיקת רישיונות, גרסאות ומידת הכיסוי של מקורות הנתונים.
3. ייבוא הטקסט והמורפולוגיה ויצירת אינדקס היקרויות.
4. יצירת ערכים מילוניים, צורות נטייה והגדרות בעברית.
5. סיווג היקרויות לפי משמעות עם רמת ביטחון וסטטוס סקירה.
6. בדיקות שלמות, עקביות וקישוריות בין כל הרשומות.
7. בניית חבילות JSON להפצה וצריכה באפליקציות.

## איכות נתונים

המטרה היא כיסוי מלא של מילות התנ״ך, אך **אין להניח שכיסוי מילוני, ניתוח מורפולוגי וסיווג סמנטי הושלמו או אומתו** עד שיופקו דוחות בדיקה מתאימים. כל רשומה שמצריכה הכרעה לשונית תישאר מסומנת לבדיקה.

## License

Original concordance data and original documentation are licensed under **[Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)**. Commercial use (including ad-supported apps) is permitted subject to attribution and other license conditions.

See [LICENSE](LICENSE) and [ATTRIBUTION.md](ATTRIBUTION.md). Third-party sources retain their own licenses; verify each component before importing or distributing it. Future software scripts may use a separate MIT license when explicitly marked.
