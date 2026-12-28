# הערך המורחב: מבנה ותהליך

לכל ערך שני טקסטים, וכל אחד מהם נערך במקום אחד בלבד:

| | פירוש תמציתי | ערך מורחב |
|---|---|---|
| קובץ מקור | `data/drafts/<אות>.txt` | `data/lexicon/<אות>.txt` |
| תוצר | `definitionHe` ב-`data/alphabet`, ומשם `app/v1` (רק ב-`publish-app`) | `data/lexicon/json/<אות>.json` |
| היקף | עד 160 תווים; עד 220 כשיש ארבע משמעויות ומעלה | בלי הגבלה: כל המשמעויות המבוססות |
| תצוגה | מיד באפליקציה ובאתר | בעמוד הערך באתר; פורמט אפליקציה עתידי |

`app/v1` לא השתנה: אותם שדות, אותו סדר, אותם מזהים. הערך המורחב הוא פורמט חדש לצידו.

## הקובץ `data/lexicon/<אות>.txt`
קובץ טקסט שנוח לקרוא ולהשוות ב-diff. כללי הכתיבה: [LEXICON_REVIEW_BRIEF.md](LEXICON_REVIEW_BRIEF.md).
```
@strong|lexId|ok/edit/uncertain
G|פירוש תמציתי (רק אם השתנה)
S|מספר|בניין או -|ודאות c/p/d (+f מושאל)|משמעות (או = כשהיא זהה לתמציתי)|פסוקים|מקורות
X|מספר|משמעות שהוצאה משימוש, והסיבה
P|צירוף|משמעות|פסוקים
N|מחלוקת או ספק
R|strong|lexId|קשר
W|סוג|חומרה|מה היה פגום בפירוש הקודם
```

## ה-JSON (`schemas/lexicon.schema.json`)
`python3 scripts/lexicon.py build` מצרף לטקסט שדות שמחושבים מהמקורות ולא נכתבים ביד:
- `language`, `partOfSpeech`, `gender`, `stems` — מהמורפולוגיה של MorphHB, לפי ההיקרויות.
- `root` — מ-`etym` של LexicalIndex, עם `status: "source-asserted"`: זו טענת המקור, לא הכרעה שלנו. אין שורש במקור: `null`.
- `homographs` — כל הערכים בעלי אותם עיצורים. `bdb` — הרשומות ב-BDB המלא ואופן ההצמדה (`join`): `unique` רשומה אחת לפי Strong וניקוד; `weak`, `ambiguous` עדות חלקית או כמה רשומות; `verses` הרשומה מצטטת את פסוקי הערך עצמו; `manual` הצמדה שנקבעה ביד (`OVERRIDES` ב-`scripts/bdb_full.py`); `none` אין ב-BDB רשומה למילה.
- `review` — ההכרעה, מי ומתי, הממצאים, והאם נבדק בביקורת שנייה. `editoriallyApproved` הוא תמיד `false`.

### `senseId`
`H<strong>-<lexId>.<n>`, למשל `H1288-bzi.5` (לקלל, בלשון נקייה). הכללים:
1. המזהה קבוע. שיפור ניסוח או הוספת פסוק אינם משנים אותו.
2. משמעות חדשה מקבלת את המספר הפנוי הבא, גם אם מקומה באמצע הרשימה. הסדר בקובץ הוא סדר התצוגה.
3. משמעות שנמחקה או מוזגה נרשמת בשורת `X`, והמספר שלה לא יחזור לשימוש.

`tests/test_lexicon.py` נכשל אם מזהה שפורסם ב-`data/lexicon/sense-ids.txt` נעלם בלי שורת `X`.

## מקורות
| סימון | מקור | רישיון |
|---|---|---|
| `B…`, `BA…` | BDB המלא (1906), עברית וארמית, דרך ספריא (`scripts/bdb_full.py`). הסיומת היא הבניין ומספר המשמעות: `BPi5` | נחלת הכלל |
| `S` | Strong, מ-HebrewLexicon המקובע | נחלת הכלל; הקובץ CC BY 4.0 |
| `OCC` | קריאה ישירה של ההיקרויות ב-MorphHB המקובע | CC BY 4.0 |
| `J` | ג׳סטרו, לארמית | נחלת הכלל |
| `Rashi@…`, `Radak@…`, `MetzudatZion@…` | מפרשים, דרך ספריא: עדות לפירוש ההקשר, לא למשמעות מילונית יחידה | נחלת הכלל |

הכלי `check` דוחה מקור שאינו קיים: תג BDB שאינו ברשומה של הערך, פסוק שהמילה אינה בו, או בניין שאינו מתועד.
Klein (1987) ובן-יהודה מופיעים במטמון של ספריא, אך לא שימשו מקור: הראשון תחת רישיון לא מסחרי, והשני מערבב רבדים מאוחרים.

## הפקודות
```bash
python3 scripts/bdb_full.py crawl && python3 scripts/bdb_full.py map   # פעם אחת: BDB המלא והצמדתו לערכים
python3 scripts/lexicon.py dossier                                     # תיקי מחקר באצוות
python3 scripts/lexicon.py check|collect <קבצים>                       # ביקורת ראשונה
python3 scripts/lexicon.py dossier2                                    # תיקים לביקורת השנייה: כל מה שהשתנה, מדגם מהשאר, וליקויים שסומנו אוטומטית
python3 scripts/lexicon.py check2|collect2 <קבצים>                     # ביקורת שנייה, בידי סוכן אחר
python3 scripts/lexicon.py bdb KEY · occ KEY · verse REF · comm REF    # חיפוש: BDB, היקרויות, פסוק, מפרשים
python3 scripts/lexicon.py normalise                                   # כתיב אחיד של שמות הבניינים בפירוש התמציתי
python3 scripts/lexicon.py apply                                       # התמציתיים שהשתנו -> drafts ו-alphabet
python3 scripts/lexicon.py build && python3 scripts/lexicon.py report  # JSON ודוח התקדמות
```
`reviews/lexicon-2/ledger.tsv` הוא נקודת הביקורת: ערך שנרשם בו לא ייבדק שוב. עצירה באמצע אינה מאבדת עבודה.
