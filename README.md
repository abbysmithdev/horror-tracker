# Horror movie watch

A horror release tracker that refreshes itself every day from TMDB.

- `horror_watch.html`: the page
- `films.json`: the data the page shows (rewritten by the daily refresh)
- `announced.json`: films announced without a firm date. Edit this by hand; a film drops off it automatically once TMDB gives it a date.
- `fetch_horror_films.py`: pulls horror films from TMDB and writes films.json
- `.github/workflows/refresh_horror_films.yml`: runs the script daily and commits the result

Needs a repository secret named `TMDB_TOKEN` holding your TMDB API Read Access Token.

This product uses the TMDB API but is not endorsed or certified by TMDB.
