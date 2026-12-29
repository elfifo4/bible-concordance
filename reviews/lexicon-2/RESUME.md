# איך ממשיכים

המצב והתוצאות: [docs/LEXICON_REPORT.md](../../docs/LEXICON_REPORT.md). שתי הביקורות הושלמו לכל 9,241 הערכים, וגם בדיקה שלישית ל-145 הערכים שב-`flagged.tsv`, והפירושים הוחלו על `data/drafts` ו-`data/alphabet`. `app/v1` לא השתנה.

1. **מונחי דקדוק בפירושים התמציתיים** (״בבינוני״, ״כשם עצם״): 51 פירושים. ההשלמה והקיצור (`scripts/gloss_pass.py`) הסתיימו.
2. **שיוך משמעויות** לדבר (1697|cqm), שוב (7725|mlk), קודש (6944|ldt), עין (5869|jio), קרא (7121|lln): `senses.py tasks`, שני מסווגים לפי `sense-pilot/annotator-instructions.md`, `score`, ואז `judge`.
3. **הכרעות בעל הפרויקט:** `open-questions.md`.
