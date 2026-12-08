# הצעה: כלל הגנה (ruleset) לענף main

**מצב (2026-12-08):** הצעה בלבד, לא הוחלה. ל-`main` אין כרגע הגנה ואין rulesets. בעל הפרויקט מחליט אם להחיל אותה.

## מה הכלל עושה
- כל שינוי ב-`main` עובר דרך pull request. דחיפה ישירה נחסמת.
- אין דרישה לאישור סוקר (0 אישורים), כי לפרויקט מתחזק אחד. אחרת אי אפשר למזג PR של עצמך.
- אין מחיקה של `main` ואין force-push.
- תפקיד Admin (בעל המאגר) יכול לעקוף את הכלל במקרה חירום (`bypass_mode: always`).
- אין דרישה לבדיקות CI: לפי החלטת הבעלים הבדיקות רצות מקומית ו-`tests.yml` ידני בלבד.

השפעה על העבודה: מיזוג דרך REST (`gh api -X PUT …/pulls/<N>/merge`) ממשיך לעבוד. `pages.yml` אינו דוחף לענף, ולכן אינו מושפע.

## הפקודה להחלה
```bash
gh api -X POST repos/elfifo4/bible-concordance/rulesets --input - <<'JSON'
{
  "name": "main: require pull request",
  "target": "branch",
  "enforcement": "active",
  "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
  "rules": [
    {"type": "pull_request", "parameters": {
      "required_approving_review_count": 0,
      "dismiss_stale_reviews_on_push": false,
      "require_code_owner_review": false,
      "require_last_push_approval": false,
      "required_review_thread_resolution": false}},
    {"type": "deletion"},
    {"type": "non_fast_forward"}
  ],
  "bypass_actors": [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}]
}
JSON
```

בדיקה: `gh api repos/elfifo4/bible-concordance/rulesets`. ביטול: `gh api -X DELETE repos/elfifo4/bible-concordance/rulesets/<id>`.
