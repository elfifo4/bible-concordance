# אות ה׳ — בקרת מילון ומקורות

- **156 ערכים מילוניים**, **9,669 היקרויות**, ב־**39 ספרי מקרא**.
- נוסחו 156 פירושים עבריים ראשוניים, נשמרו קטעי Strong מקוריים וקטעי BDB לפי LexicalIndex.
- בוצע אימות אוטומטי של 9,669 הטוקנים מול MorphHB: מזהה, פסוק, צורת מילה, למה ומורפולוגיה. **218 מיקומי טוקנים תוקנו** לפי המקור.
- המקורות מקובעים ל־HebrewLexicon `21c9add13bc727d3a951361778e97e3ff7afd1ce` ול־MorphHB `db6c5c9b46b8f39346f10915ddb1a70dcd429901`.
- חריג מתועד: **Strong H2007** אינו מופיע ישירות ב־LexicalIndex; קטע BDB משויך דרך H2004, ערך כינוי גוף מקביל. אין להציגו כהצלבה ישירה.
- הפירושים בעברית **טרם עברו אישור עריכתי אנושי**, וייתכנו משמעויות הדורשות דיוק. גם שיוך פרטני של כל היקרות למשמעות אינו מאושר ידנית.
- להרצה חוזרת: `node scripts/build-he-dictionary.cjs`.

הבדיקות מוכיחות התאמה טכנית למקורות, לא אישור פרשני סופי.

## Regenerated with scripts/concordance.py (2026-11-25)
- `generate --letter ה --write`: ערכים 156→172 (ערכי הומוגרף לפי AugIndex), היקרויות 9,669→9,963, 218 מיקומי `tokenPosition` הוחזרו לסמנטיקת הזרם הכתוב (מילות קרי בהערה אינן מקבלות מיקום).
- `data/drafts/ה.txt`: הוסרה קידומת "ערך;" מ־124 פירושים; נכתבו 16 פירושים חדשים ונוסחו מחדש 73 פירושים (דלים, חוזרים על השורש, סימוני "לבדיקה", ארמית ללא "בארמית:").
- `enrich`, `lint --letter ה` → 0 הפרות; `audit --letter ה` → PASS (0 כשלי מיקום/צורה/למה/מורפולוגיה, 0 כשלי קטעי Strong/BDB); `audit --all` → 22/22.
- כל הערכים: פירוש עברי, קטעי Strong ו־BDB מקוריים, `editoriallyApproved: false`. הסקריפט הישן של האות אינו בשימוש עוד ואין להריצו (ידרוס את התיקונים).


- 2026-12-08: rewrote 93 terse glosses (selected by `scripts/select_terse_glosses.py`: under 25 characters, bare name/epithet phrase, proper name without context, or `uncertain` without a hedge) per `docs/DEFINITION_STYLE_GUIDE.md`; `enrich`, `lint` 0, `audit` PASS. Still drafts, none editorially approved.

- 2026-12-08: Claude's researched decisions at the owner's request (`scripts/sefaria_research.py` dossiers: BDB via Sefaria, Rashi, Radak, Ibn Ezra, Metzudot, Ralbag, Malbim, Steinsaltz): 153 approved, 19 edited, all 172 `ai-decided` (`reviews/ה-ai-decisions.txt`); lint 0, audit PASS. Not editorially approved.
