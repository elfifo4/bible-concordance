# אות ט׳ — מצב עבודה ובקרת מקורות

## היקף
- 95 ערכים מילוניים לפי `data/alphabet/ט.json` (Strong H2868–H2967, לא כל המספרים בטווח).
- 990 היקרויות; 37 ספרי מקרא שונים.
- מקור מורפולוגי: MorphHB, גרסה `db6c5c9b46b8f39346f10915ddb1a70dcd429901`.
- מקור מילוני: HebrewLexicon, גרסה `21c9add13bc727d3a951361778e97e3ff7afd1ce`.

## מה נבדק
- מבנה קובץ ט׳, 95 רשומות, סך 990 היקרויות, קיום שדות מזהה פסוק/טוקן/למה/צורה ומספר Strong תואם.
- הוכן `tests/tet-source-audit.cjs` להשוואת כל 990 ההיקרויות לטוקנים המקוריים לפי מזהה, פסוק, מיקום, צורה, למָה ומורפולוגיה; בדיקה שהערך קיים במילון Strong; וכאשר קיימים קטעי מקור שמורים, השוואה מדויקת שלהם למקור.

## טרם הושלם
- **95 פירושים בעברית נוספו לקובץ בענף העבודה, עם קטעי Strong מקוריים שנבדקו מול גרסה מקובעת. עדיין נדרשת בקרת עריכה, והגדרות אינן מאושרות סופית**. אין להציגם כמאומתים.
- קטעי Strong המקוריים נשמרו עבור כל 95 הערכים; BDB טרם הוצלב ברמת ערך וטרם נשמרו קטעיו. בשני ערכים (H2878 ו־H2920) אין תגית meaning במקור Strong, ולכן הפירוש האנגלי נשען על usage.
- לא הורצה בדיקת Node מלאה; יש לבצע בהמשך על ה־MacBook באמצעות Claude, בהתאם להחלטה המתועדת ב־`docs/VAV_AUDIT.md`.
- לא בוצעה סקירה פרטנית של כל 990 הפסוקים או בדיקת תצוגה בדפדפן.

## פקודות להרצה בהמשך
```bash
node tests/tet-source-audit.cjs
```

**סטטוס: 95 פירושים ראשוניים וקטעי Strong שמורים; אימות BDB, הרצת CI ובקרת עריכה טרם הושלמו.** זהו מסמך התקדמות, ולא אישור סופי לאות ט׳.

## התקדמות — 22 בנובמבר 2026
- שלפנו את blob המקור של Strong לפי SHA `6ea1abdaf8c095a634097014dea43428ea5f358f` ואת blob BDB לפי SHA `21bb98cab34334cd500553addc38aca6792f7bce` דרך GitHub connector.
- נכתבו 95 פירושים בעברית ונשמרו source/meaning/usage (כולל XML) מ־Strong, ללא הצגת הפירושים כאישור עריכתי סופי.
- בדיקת עקביות פנימית: 95 רשומות, 990 מזהי טוקן ייחודיים. נדרש אימות מול 37 קובצי MorphHB המקוריים והרצת הבדיקות המקומית.

## השלמת הצלבת BDB — 22 בנובמבר 2026
- לכל 95 הערכים אותר מזהה BDB באמצעות ההפניה ב־LexicalIndex.xml בגרסת המקור המקובעת, ונשמר קטע XML מילוני מקורי התואם ל־BrownDriverBriggs.xml. זוהי בדיקת התאמת מקור, **לא** אישור פרשני של הניסוח העברי.
- 95/95 ערכים מכילים פירוש עברי, Strong וקטע BDB; 990 היקרויות רשומות. בדיקת העקביות הפנימית אינה שקולה להשוואה מלאה מול MorphHB.
- **מגבלה שנותרה:** טרם הורצה בדיקת `node tests/tet-source-audit.cjs` מול 37 קובצי MorphHB; סביבת העבודה אינה יכולה להוריד את קובצי המקור דרך רשת רגילה. בדיקת CI המקומית במקבוק נדחתה במפורש לפי החלטת המשתמש. אין לסמן `occurrenceCountChecked` או `editoriallyApproved` כ־true ללא בדיקה בפועל.
- **סטטוס נכון:** מקור Strong/BDB מוצלב, הגדרות עבריות ממתינות לבקרת עריכה, אימות MorphHB מלא ממתין להרצה.

## בדיקת מקור אוטומטית — 22 בנובמבר 2026
- `node tests/tet-source-audit.cjs` עבר ב־GitHub Actions עבור 95 ערכי Strong/BDB וכל 990 ההיקרויות מול גרסאות המקור המקובעות.
- תוקנו 27 מיקומי טוקנים בהתאם למיקומם בקובצי MorphHB. ההשוואה בודקת מזהה, פסוק, מיקום, צורה, למה ומורפולוגיה.
- הוסרה הנחה שגויה שלפיה כל צורת נטייה חייבת להתחיל באות הראשונה של הערך המילוני.
- **בקרת עריכה לשונית של 95 ההגדרות בעברית עדיין ממתינה**; אין לסמן `editoriallyApproved` כאמת.

## Regenerated with scripts/concordance.py (2026-11-25)
- `generate --letter ט --write`: ערכים 95→106 (ערכי הומוגרף לפי AugIndex), היקרויות 990→1,733, 27 מיקומי `tokenPosition` הוחזרו לסמנטיקת הזרם הכתוב (מילות קרי בהערה אינן מקבלות מיקום).
- `data/drafts/ט.txt`: הוסרה קידומת "ערך;" מ־0 פירושים; נכתבו 11 פירושים חדשים ונוסחו מחדש 20 פירושים (דלים, חוזרים על השורש, סימוני "לבדיקה", ארמית ללא "בארמית:").
- `enrich`, `lint --letter ט` → 0 הפרות; `audit --letter ט` → PASS (0 כשלי מיקום/צורה/למה/מורפולוגיה, 0 כשלי קטעי Strong/BDB); `audit --all` → 22/22.
- כל הערכים: פירוש עברי, קטעי Strong ו־BDB מקוריים, `editoriallyApproved: false`. הסקריפט הישן של האות אינו בשימוש עוד ואין להריצו (ידרוס את התיקונים).


- 2026-12-08: rewrote 11 terse glosses (selected by `scripts/select_terse_glosses.py`: under 25 characters, bare name/epithet phrase, proper name without context, or `uncertain` without a hedge) per `docs/DEFINITION_STYLE_GUIDE.md`; `enrich`, `lint` 0, `audit` PASS. Still drafts, none editorially approved.

- 2026-12-08: Claude's researched decisions at the owner's request (`scripts/sefaria_research.py` dossiers: BDB via Sefaria, Rashi, Radak, Ibn Ezra, Metzudot, Ralbag, Malbim, Steinsaltz): 84 approved, 22 edited, 0 uncertain, all 106 `ai-decided` (`reviews/ט-ai-decisions.txt`); lint 0, audit PASS. Not editorially approved.
