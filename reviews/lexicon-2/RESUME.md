# איך ממשיכים

המצב והתוצאות: [docs/LEXICON_REPORT.md](../../docs/LEXICON_REPORT.md). שתי הביקורות הושלמו לכל 9,241 הערכים, וגם בדיקה שלישית ל-145 הערכים שב-`flagged.tsv`, והפירושים הוחלו על `data/drafts` ו-`data/alphabet`. `app/v1` לא השתנה.

1. **שיוך משמעויות למילים נוספות:** `senses.py tasks`, שני מסווגים לפי `sense-pilot/annotator-instructions.md`, `score`, ואז `judge --against-bdb`. 26 מילים הושלמו. לפני הסיווג כדאי לוודא שלכל בניין של המילה יש משמעות.
2. **הכרעות בעל הפרויקט:** `open-questions.md`.
