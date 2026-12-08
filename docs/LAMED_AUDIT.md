# אות ל׳ — בקרת מילון ומקורות

- **145 ערכים מילוניים**, **8,769 היקרויות**, מתוך **39 ספרי מקרא**.
- לכל 145 הערכים נוסח פירוש עברי ראשוני, נרשמו קטעי המקור המדויקים מ־Strong ונשמרו קטעי BDB בהתאם להפניות ב־LexicalIndex.xml.
- המקורות מוצמדים לגרסאות HebrewLexicon `21c9add13bc727d3a951361778e97e3ff7afd1ce` ו־MorphHB `db6c5c9b46b8f39346f10915ddb1a70dcd429901`.
- בדיקת GitHub Actions עברה: התאמת מזהי הטוקנים, הפסוקים, צורת המילה, הלמה והמורפולוגיה לכל 8,769 ההיקרויות; תוקנו **239 מיקומי טוקנים** לפי סדר המילים בקובצי MorphHB.
- בדיקת הנתונים גם אישרה קיום 145 פירושים עבריים ו־145 קטעי Strong/BDB.
- **לא בוצעה בקרת עריכה אנושית מלאה של הפירושים**. הם טיוטות המבוססות על מקורות מילוניים, ואסור להציגם כמאושרים מבחינה מחקרית. גם שיוך היקרויות למשמעויות ספציפיות לא נבדק ידנית.
- ניתן לשחזר את העיבוד והבדיקות באמצעות `node scripts/build-lamed-dictionary.cjs` עם גישה למקורות המקובעים.

הבדיקות מאמתות התאמה טכנית למקורות, לא נכונות פרשנית מלאה של כל פירוש.

## Regenerated with scripts/concordance.py (2026-11-25)
- `generate --letter ל --write`: ערכים 145→172 (ערכי הומוגרף לפי AugIndex), היקרויות 8,769→9,753, 239 מיקומי `tokenPosition` הוחזרו לסמנטיקת הזרם הכתוב (מילות קרי בהערה אינן מקבלות מיקום).
- `data/drafts/ל.txt`: הוסרה קידומת "ערך;" מ־92 פירושים; נכתבו 27 פירושים חדשים ונוסחו מחדש 81 פירושים (דלים, חוזרים על השורש, סימוני "לבדיקה", ארמית ללא "בארמית:").
- `enrich`, `lint --letter ל` → 0 הפרות; `audit --letter ל` → PASS (0 כשלי מיקום/צורה/למה/מורפולוגיה, 0 כשלי קטעי Strong/BDB); `audit --all` → 22/22.
- כל הערכים: פירוש עברי, קטעי Strong ו־BDB מקוריים, `editoriallyApproved: false`. הסקריפט הישן של האות אינו בשימוש עוד ואין להריצו (ידרוס את התיקונים).


- 2026-12-08: rewrote 72 terse glosses (selected by `scripts/select_terse_glosses.py`: under 25 characters, bare name/epithet phrase, proper name without context, or `uncertain` without a hedge) per `docs/DEFINITION_STYLE_GUIDE.md`; `enrich`, `lint` 0, `audit` PASS. Still drafts, none editorially approved.

- 2026-12-08: Claude's researched decisions at the owner's request (`scripts/sefaria_research.py` dossiers: BDB via Sefaria, Rashi, Radak, Ibn Ezra, Metzudot, Ralbag, Malbim, Steinsaltz): 130 approved, 42 edited, 0 uncertain, all 172 `ai-decided` (`reviews/ל-ai-decisions.txt`); lint 0, audit PASS. Not editorially approved.
