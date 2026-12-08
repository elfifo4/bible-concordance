# אות כ׳ — בקרת מילון ומקורות

- 273 פירושים עבריים ראשוניים; 273 התאמות Strong ו־273 התאמות BDB דרך LexicalIndex, ללא חוסרים.
- 11,708 היקרויות ב־39 ספרים הושוו למקור MorphHB לפי מזהה, פסוק, צורת מילה, למה ומורפולוגיה; ללא אי־התאמות בשדות אלו. 363 מיקומי טוקנים תוקנו ונבדקו מחדש מול דוחות הבקרה.
- HebrewLexicon: `21c9add13bc727d3a951361778e97e3ff7afd1ce`; MorphHB: `db6c5c9b46b8f39346f10915ddb1a70dcd429901`.
- נתוני היקרויות ופירושים: `data/alphabet/כ.json`; מקור מילוני מלא לפי מזהה Strong: `data/alphabet/כ.sources.json`. האתר משלב את הקבצים בעת הטעינה. הפיצול נדרש עקב מגבלת העלאת קובץ גדול.
- דוחות אימות לפי קבוצות ספרים: `data/kaf-audit/morphhb-01.json` עד `morphhb-05.json`.
- להרצה חוזרת מקומית: `node scripts/build-kaf-dictionary.cjs`; אפשר להוסיף `--check-only`. CI מקומי ובדיקת דפדפן עדיין לא הורצו. אין אישור עריכתי אנושי לפירושים בעברית או לשיוך משמעויות לכל היקרות.

## Regenerated with scripts/concordance.py (2026-11-25)
- `generate --letter כ --write`: ערכים 273→323 (ערכי הומוגרף לפי AugIndex), היקרויות 11,708→18,474, 363 מיקומי `tokenPosition` הוחזרו לסמנטיקת הזרם הכתוב (מילות קרי בהערה אינן מקבלות מיקום).
- `data/drafts/כ.txt`: הוסרה קידומת "ערך;" מ־241 פירושים; נכתבו 50 פירושים חדשים ונוסחו מחדש 179 פירושים (דלים, חוזרים על השורש, סימוני "לבדיקה", ארמית ללא "בארמית:").
- קובץ הצד `כ.sources.json` הוסר: קטעי Strong/BDB נשמרים כעת בתוך `כ.json` כמו בשאר האותיות, וקוד הטעינה המיוחד הוסר מ־`docs/index.html`. דוחות `data/kaf-audit/` הם היסטוריים (לפני תיקון המיקומים).
- `enrich`, `lint --letter כ` → 0 הפרות; `audit --letter כ` → PASS (0 כשלי מיקום/צורה/למה/מורפולוגיה, 0 כשלי קטעי Strong/BDB); `audit --all` → 22/22.
- כל הערכים: פירוש עברי, קטעי Strong ו־BDB מקוריים, `editoriallyApproved: false`. הסקריפט הישן של האות אינו בשימוש עוד ואין להריצו (ידרוס את התיקונים).


- 2026-12-08: rewrote 108 terse glosses (selected by `scripts/select_terse_glosses.py`: under 25 characters, bare name/epithet phrase, proper name without context, or `uncertain` without a hedge) per `docs/DEFINITION_STYLE_GUIDE.md`; `enrich`, `lint` 0, `audit` PASS. Still drafts, none editorially approved.

- 2026-12-08: Claude's researched decisions at the owner's request (`scripts/sefaria_research.py` dossiers: BDB via Sefaria, Rashi, Radak, Ibn Ezra, Metzudot, Ralbag, Malbim, Steinsaltz): 306 approved, 17 edited, 0 uncertain, all 323 `ai-decided` (`reviews/כ-ai-decisions.txt`); lint 0, audit PASS. Not editorially approved.
