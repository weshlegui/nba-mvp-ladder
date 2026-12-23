# nba-mvp-ladder

Ce dépôt met à jour automatiquement `mvp-ladder.json` avec le dernier Kia MVP Ladder de NBA.com.

- `scripts/update_ladder.py` : lit l'article de la semaine et écrit `mvp-ladder.json`
- `.github/workflows/mvp-ladder.yml` : lance le script le vendredi soir, puis le samedi et le dimanche matin
- `mvp-ladder.json` : le classement lu par la page `nba-2026-27.html` (déjà rempli avec l'édition du 18 décembre 2026)

Si l'article est illisible ou si sa structure change, le script s'arrête avec une erreur et ne modifie pas le fichier.
