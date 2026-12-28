# איפה העבודה נעצרה, ואיך ממשיכים

נעצר בנקודה בטוחה ב-28.12.2026. הכול בענף `data/lexicon-professional-review`. שום דבר לא מוזג ולא פורסם; `app/v1` ו-`data/drafts` לא השתנו.

## מצב
- ביקורת ראשונה: 9,241 מתוך 9,241.
- ביקורת שנייה: כל הערכים חוץ מאצווה `second-150` וממה שנוסף אחרי שהאצוות נבנו (הטור `second` ב-`ledger.tsv` ריק).
- הפירושים החדשים נמצאים ב-`data/lexicon/<אות>.txt` (שורות `G|`). הם **עוד לא הוחלו** על `data/drafts` ו-`data/alphabet`, ולכן שלוש בדיקות ב-`tests/test_lexicon.py` נכשלות עד שלב 4.
- שיוך משמעויות: הקבצים ב-`data/senses/`. חסרות: דבר, שוב, קודש, עין, קרא.

## מה נשאר, לפי הסדר
1. ביקורת שנייה לאצווה 150 ולשאריות: `python3 scripts/lexicon.py dossier2 --sample 100`.
2. סיבוב שלישי לממצאים מכניים (מילה נדירה עם פירושים מתחרים שהפירוש התמציתי מציג אחד מהם כוודאי; כינוי מוצא שלא אומר מאיזו עיר): `dossier2 --flagged`, ואחר כך `collect2 --again`.
3. כתיב חלופי שלא נאמר במפורש: 5745|jdf, 6827|kyi, 5858|jhw, 6837|kys, 38|abl, 532|avj, 2880|eom, 3299|ffh, 3185|fan. הצמדת BDB של 7497|mby: הרשומה הנכונה BDB09491.
4. `lexicon.py normalise` → `apply` → `build` → `report` → `integrity.py` → `note_refs.py`.
5. מדגם לפני/אחרי: `quality_sample.py sample`, שני שופטים, `quality_sample.py score`.
6. שיוך משמעויות למילים החסרות, שופט עיוור (`senses.py judge`), והשלמת `docs/SENSE_PILOT.md`.
7. כל הבדיקות: `lint`, `validate`, `audit --all`, unittest, Node, ייצוא לתיקייה זמנית.
8. `docs/LEXICON_REPORT.md` (הדוח המסכם), `docs/STATUS.md`, ופתיחת PR אל `main`. בלי מיזוג ובלי `publish-app`.
