# דוח אימות האות ו׳

## תחום הבדיקה
10 ערכי Strong (H2051–H2060), 31 היקרויות. כל 31 מזהי הטוקנים אותרו ב־Open Scriptures MorphHB (WLC) בפסוקים הנכונים, עם מספר Strong וצורת המילה המתאימים. זוהי בדיקה ידנית של תוכן המקור המקוון בענף master; הבדיקה האוטומטית `tests/vav-source-audit.cjs` משווה גם מזהה טוקן, מיקום, ניקוד, למָה ומורפולוגיה **לגרסאות המקור הנעולות**.

## רשימת 31 ההיקרויות שנבדקו מול MorphHB
| Strong | מילה | פסוקים |
|---|---|---|
| H2051 | וְדָן | יחזקאל כ״ז, י״ט |
| H2052 | וָהֵב | במדבר כ״א, י״ד |
| H2053 | וָו | שמות כ״ו, ל״ב; כ״ו, ל״ז; כ״ז, י׳; כ״ז, י״א; כ״ז, י״ז; ל״ו, ל״ו; ל״ו, ל״ח; ל״ח, י׳; ל״ח, י״א; ל״ח, י״ב; ל״ח, י״ז; ל״ח, י״ט; ל״ח, כ״ח |
| H2054 | וָזָר | משלי כ״א, ח׳ |
| H2055 | וַיְזָתָא | אסתר ט׳, ט׳ |
| H2056 | וָלָד | בראשית י״א, ל׳ |
| H2057 | וַנְיָה | עזרא י׳, ל״ו |
| H2058 | וָפְסִי | במדבר י״ג, י״ד |
| H2059 | וַשְׁנִי | דברי הימים א׳ ו׳, י״ג (מספור המסורה; ב־KJV מספור אחר) |
| H2060 | וַשְׁתִּי | אסתר א׳, ט׳; א׳, י״א; א׳, י״ב; א׳, ט״ו; א׳, ט״ז; א׳, י״ז; א׳, י״ט; ב׳, א׳; ב׳, ד׳; ב׳, י״ז |

## מילונים
- Strong: עשרת ערכי XML H2051–H2060 נבדקו מול https://raw.githubusercontent.com/openscriptures/HebrewLexicon/master/HebrewStrong.xml (שורות 12258–12317).
- BDB: עשרת קטעי הפתיחה נבדקו מול https://raw.githubusercontent.com/openscriptures/HebrewLexicon/master/BrownDriverBriggs.xml (שורות 11647–11683; וָלָד: ערך j.bn.ab בשורה 18449).
- המקורות מכילים הסתייגויות שיש לשמר: H2051 ו־H2052 זיהוי מסופק, H2054 משמעות/נוסח מסופקים, H2059 שם פרטי לפי המסורה בלבד.
- אין לשנות את `editoriallyApproved` ל־true בלי אישור עריכתי עצמאי.

## בדיקות
- בדיקת נתונים ישירה: 10/10 ערכים, 31/31 מזהים ופסוקים מול רשימת הבקרה — עברה.
- `tests/vav-source-audit.cjs`: קוד ביקורת אוטומטי נוסף לפרויקט. הוא נועד להרצה ב־GitHub Actions ומוריד מקורות לפי גרסאות SHA. **אין בדוח זה אישור ש־GitHub Actions השלים ריצה מוצלחת.** 
- תצוגת האתר החי: לא נבדקה כאן בדפדפן. אין לסמן אותה כמאומתת בלי בדיקה.

## מקורות מקראיים
https://github.com/openscriptures/morphhb/tree/master/wlc — קובצי Gen, Exod, Num, Ezra, Esth, 1Chr, Prov, Ezek.

## החלטת עבודה — 22 בנובמבר 2026
המשתמש החליט **לדחות את הרצת בדיקות ה־CI**. בהמשך הוא יבקש מ־Claude להריץ את הבדיקות **מקומית על ה־MacBook שלו**. אין להציג את הבדיקות כאילו כבר הורצו או עברו, ואין לעכב את המשך פיתוח הקונקורדנציה רק בשל ההמתנה להרצה המקומית. לאחר ההרצה יש לתעד את הפקודות, התוצאות והשגיאות (אם יהיו) ולעדכן את סטטוס האימות בהתאם.

פקודות מוצעות ל־Claude, מתוך שורש הריפו:
```bash
node tests/vav-definitions.test.cjs
node tests/vav-source-audit.cjs
for test in tests/*.test.cjs; do node "$test" || exit 1; done
```
הבדיקה `vav-source-audit.cjs` ניגשת למקורות ברשת, ולכן דורשת חיבור לאינטרנט.

## בדיקת מקור אוטומטית — 22 בנובמבר 2026
- `node tests/vav-source-audit.cjs` עבר ב־GitHub Actions עבור 10 ערכים וכל 31 ההיקרויות מול גרסאות המקור המקובעות.
- תוקנו מיקומי שני טוקנים: `0235f` מ־13 ל־14, ו־`17qry` מ־11 ל־12, גם בקובץ האות וגם בקובץ ההיקרויות הנפרד.
- **בקרת עריכה לשונית של הפירושים בעברית עדיין ממתינה**; אין לסמן `editoriallyApproved` כאמת.

## Regenerated with scripts/concordance.py (2026-11-25)
- `generate --letter ו --write`: ערכים 10→10 (ערכי הומוגרף לפי AugIndex), היקרויות 31→31, 2 מיקומי `tokenPosition` הוחזרו לסמנטיקת הזרם הכתוב (מילות קרי בהערה אינן מקבלות מיקום).
- `data/drafts/ו.txt`: הוסרה קידומת "ערך;" מ־0 פירושים; נכתבו 0 פירושים חדשים ונוסחו מחדש 0 פירושים (דלים, חוזרים על השורש, סימוני "לבדיקה", ארמית ללא "בארמית:").
- `enrich` לא הורץ על ו׳ כדי לשמור את ערכי `definitionConfidence` שנקבעו ידנית בפיילוט (high/uncertain/disputed); `data/drafts/ו.txt` נשמר לעיון בלבד.
- `lint --letter ו` → 0 הפרות; `audit --letter ו` → PASS (0 כשלי מיקום/צורה/למה/מורפולוגיה, 0 כשלי קטעי Strong/BDB); `audit --all` → 22/22.
- כל הערכים: פירוש עברי, קטעי Strong ו־BDB מקוריים, `editoriallyApproved: false`. הסקריפט הישן של האות אינו בשימוש עוד ואין להריצו (ידרוס את התיקונים).


- 2026-12-08: rewrote 3 terse glosses (selected by `scripts/select_terse_glosses.py`: under 25 characters, bare name/epithet phrase, proper name without context, or `uncertain` without a hedge) per `docs/DEFINITION_STYLE_GUIDE.md`; `enrich`, `lint` 0, `audit` PASS. Still drafts, none editorially approved.
