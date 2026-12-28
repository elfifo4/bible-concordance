# הכרעה עריכתית בפירושים

פירוש עברי עובר שלושה שלבים נפרדים: **טיוטה** (`draft`), **נבדק מול המקורות** (`source-checked-pending-editorial-review`) ו**מאושר עריכתית** (`approved`). רק עורך אנושי מעביר ערך לשלב האחרון, ורק דרך הפקודה `approve`. שום סקריפט ושום מודל אינם מאשרים ערכים, ואין אישור גורף.

## מי מחליט
העורך (או העורכים) נקבע על ידי בעל הפרויקט. שם העורך נרשם בכל ערך שאושר (`reviewedBy`) עם תאריך ההכרעה (`reviewedAt`).

## התהליך לאות אחת
1. יצירת הגיליון: `python3 scripts/concordance.py review-sheet --letter ו` → `reviews/ו.md`.
   שורה לכל ערך: Strong, מזהה, ערך, חלק דיבר, מספר היקרויות, פירוש Strong באנגלית, פתיחת BDB, הפירוש העברי, ודאות, דגלי lint, פסוק לדוגמה ועמודת ״הכרעה״ ריקה.
2. העורך ממלא בעמודת ״הכרעה״ אחת מאלה (או משאיר ריק לדילוג):
   - `approve` (או `אשר`): הפירוש נכון כפי שהוא.
   - `edit: <פירוש חדש>` (או `ערוך: …`): פירוש מתוקן, שיאושר מיד.
   - `reject: <סיבה>` (או `דחה: …`): הפירוש שגוי; הערך נשאר טיוטה והסיבה נשמרת.
   - `uncertain: <הערה>` (או `ספק: …`): צריך בירור; הערך נשאר טיוטה וההערה נשמרת.
   בתוך טקסט יש לכתוב `\|` במקום `|`.
3. הפקת קובץ ההכרעות: `python3 scripts/concordance.py decisions-from-sheet --letter ו` → `reviews/ו-decisions.txt`.
   אפשר גם לכתוב את הקובץ ישירות, שורה לכל ערך: `strong|lexId|approve`, `strong|lexId|edit|<פירוש>`, `strong|lexId|reject|<סיבה>`, `strong|lexId|uncertain|<הערה>`.
4. החלה: `python3 scripts/concordance.py approve --letter ו --decisions reviews/ו-decisions.txt --reviewer "<שם העורך>"`.
   הפקודה מדפיסה ספירות בלבד ושומרת דוח ב־`build/reports/approve-ו.json`.
5. בדיקה: `lint`, `audit`, `status --write docs/STATUS.md`, ואז PR אחד עם קובץ האות, קובץ ההכרעות והגיליון.

## כללי הבטיחות של `approve`
- מסרב לאשר ערך עם דגל lint פתוח, וגם פירוש מתוקן שיש בו דגל (הערך לא משתנה).
- מסרב לאשר ערך ש־`strongSourceChecked` שלו אינו `true`.
- קובץ עם שורה פגומה או ערך לא קיים: לא נכתב דבר. עם `--strict`, גם סירוב אחד עוצר את כל הכתיבה.
- הרצה חוזרת על אותו קובץ אינה משנה דבר (idempotent).
- `edit` מעדכן גם את `data/drafts/<אות>.txt`, כך ש־`enrich` מאוחר יותר לא יחזיר את הנוסח הישן.
- `enrich` שומר אישור כל עוד הפירוש לא השתנה; שינוי בפירוש מבטל את האישור ומחזיר את הערך לבדיקה.
- `reject` או `uncertain` לערך שכבר אושר מבטלים את האישור.

## הכרעות של Claude (החלטת בעל הפרויקט, 8.12.2026)
בעל הפרויקט ביקש ש-Claude יחקור ויכריע בעצמו. ההכרעות האלה מסומנות בנפרד ואינן "אישור עריכתי":
- `python3 scripts/sefaria_research.py --letter X` מוריד מספריא (עם מטמון) את BDB לפי מספר Strong, את ג׳סטרו לארמית ואת המפרשים על הפסוקים (רש״י, רד״ק, אבן עזרא, מצודות, רלב״ג, מלבי״ם, שטיינזלץ). התוצרים נכתבים ל-`build/research/`.
- Claude כותב את `reviews/X-ai-decisions.txt` בשורות `strong|lexId|approve|מקורות`, `…|edit|פירוש|מקורות` או `…|uncertain|הערה|מקורות`. בכל שורה חובה לציין מקורות.
- `python3 scripts/concordance.py ai-decide --letter X --decisions reviews/X-ai-decisions.txt` קובע את המצב `ai-decided` ושומר את ההכרעה ב-`definitionVerification.aiDecision`, עם `by: "Claude (AI)"`, תאריך ומקורות. השדה `editoriallyApproved` נשאר `false`. הכרעה של עורך אנושי גוברת תמיד.
- **סבב 2 (28–29.12.2026):** ביקורת מחודשת של כל הערכים, שאינה מסתמכת על ההכרעות הקודמות, מול BDB המלא (1906), ההיקרויות והמפרשים, וביקורת שנייה בידי סוכנים נפרדים לכל ערך שהשתנה ולמדגם מן השאר. המקור: `data/lexicon/<אות>.txt`; היומן: `reviews/lexicon-2/ledger.tsv`; הביקורת השנייה: `reviews/lexicon-2/second-review.txt`; שאלות שמחכות להכרעת בעל הפרויקט: `reviews/lexicon-2/open-questions.md`. `python3 scripts/lexicon.py apply` מעביר את הפירושים שהשתנו ל-`data/drafts` ול-`data/alphabet`, ורושם ב-`aiDecision` גם `round: 2` ו-`replaced` (מה היה פגום). `editoriallyApproved` נשאר `false`. פירוט: [LEXICON_FORMAT.md](LEXICON_FORMAT.md), [LEXICON_PROGRESS.md](LEXICON_PROGRESS.md).
- האתר מציג "הוכרע על ידי Claude (בינה מלאכותית) לבקשת בעל הפרויקט" יחד עם המקורות.
- בדיקה שנייה ובלתי תלויה (8.12.2026): כל 774 התיקונים של הסבב הראשון נבדקו שוב בידי סוכנים נפרדים, מול התיק, ההיקרויות וספריא. 748 אושרו, 25 תוקנו ו-1 הוחזר לפירוש הקודם. כל ההחלטות שמורות ב-`reviews/second-review-verdicts.txt`, והסיבה מופיעה גם במקורות של כל ערך שהשתנה.
- בדיקה ממוקדת של ערכים שאושרו כמות שהם (8.12.2026): סקריפט בחר 4,522 ערכים בסיכון (שמות נדירים, ערכים שחולקים מילת ערך, יחידאיות). 1,698 הראשונים בסדר העדיפות (שמות נדירים וערכים "אחים") נבדקו: 1,675 אושרו ו-23 תוקנו. ההחלטות ב-`reviews/approved-recheck-verdicts.txt`; היחידאיות ושאר השמות טרם נבדקו שוב.
- המשך הבדיקה הממוקדת (8.12.2026): נבדקו עוד 1698 ערכים, 29 תוקנו (`reviews/approved-recheck-verdicts.txt`).
- המשך הבדיקה הממוקדת (8.12.2026): נבדקו עוד 1126 ערכים, 10 תוקנו (`reviews/approved-recheck-verdicts.txt`).
