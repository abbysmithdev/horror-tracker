"""Fetch horror movies from TMDB and write films.json for the Horror movie watch page.

Runs in GitHub Actions. Needs a TMDB "API Read Access Token" in the TMDB_TOKEN environment variable.
Gets: horror films with a US release in the last 365 days, and horror films dated after today.
Merges in announced.json (hand-kept list of films with no firm date). Any announced film that
TMDB now lists with a date is dropped from the announced list automatically.
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TOKEN = os.environ.get("TMDB_TOKEN", "").strip()
BASE = "https://api.themoviedb.org/3"
HORROR = 27
PAGES_RELEASED = 5   # 20 films per page, most popular first
PAGES_UPCOMING = 5
US_TYPES = {2: "Limited theaters", 3: "Theaters", 4: "Digital"}


def get(path, **params):
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}", "accept": "application/json"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                time.sleep(2 * (attempt + 1))
                continue
            raise
    raise RuntimeError(f"TMDB kept failing for {path}")


def discover(pages, **params):
    ids = []
    for page in range(1, pages + 1):
        data = get("/discover/movie", with_genres=HORROR, include_adult="false", page=page, **params)
        ids += [m["id"] for m in data.get("results", [])]
        if page >= data.get("total_pages", 1):
            break
    return ids


def details(movie_id):
    m = get(f"/movie/{movie_id}", append_to_response="release_dates,credits")
    us = []
    for country in m.get("release_dates", {}).get("results", []):
        if country.get("iso_3166_1") == "US":
            for rd in country.get("release_dates", []):
                if rd.get("type") in US_TYPES and rd.get("release_date"):
                    us.append((rd["release_date"][:10], US_TYPES[rd["type"]]))
    us.sort()
    if us:
        date, platform = us[0]
    else:
        date, platform = (m.get("release_date") or "")[:10], "No US date yet"
    companies = [c["name"] for c in m.get("production_companies", [])][:1]
    if companies:
        platform = f"{platform} ({companies[0]})"
    directors = [c["name"] for c in m.get("credits", {}).get("crew", []) if c.get("job") == "Director"]
    note = m.get("tagline") or m.get("overview") or ""
    if len(note) > 140:
        note = note[:137].rsplit(" ", 1)[0] + "..."
    return {
        "title": m.get("title") or m.get("original_title") or "",
        "date": date,
        "when": "",
        "platform": platform,
        "director": " & ".join(directors[:2]),
        "note": note,
        "source": f"https://www.themoviedb.org/movie/{movie_id}",
    }


def main():
    if not TOKEN:
        sys.exit("TMDB_TOKEN is not set. Add it as a repository secret.")
    today = dt.date.today()
    year_ago = today - dt.timedelta(days=365)
    tomorrow = today + dt.timedelta(days=1)
    three_years = today + dt.timedelta(days=3 * 365)

    released = discover(PAGES_RELEASED, region="US", with_release_type="2|3|4",
                        sort_by="popularity.desc",
                        **{"release_date.gte": year_ago.isoformat(), "release_date.lte": today.isoformat()})
    upcoming = discover(PAGES_UPCOMING, sort_by="popularity.desc",
                        **{"primary_release_date.gte": tomorrow.isoformat(),
                           "primary_release_date.lte": three_years.isoformat()})

    films, seen = [], set()
    for movie_id in released + upcoming:
        if movie_id in seen:
            continue
        seen.add(movie_id)
        row = details(movie_id)
        if row["title"] and row["date"]:
            films.append(row)
        time.sleep(0.05)

    dated_titles = {f["title"].strip().lower() for f in films}
    try:
        with open("announced.json", encoding="utf-8") as fh:
            announced = json.load(fh)
    except FileNotFoundError:
        announced = []
    for a in announced:
        if a.get("title", "").strip().lower() not in dated_titles:
            films.append({"title": a.get("title", ""), "date": "", "when": a.get("when", "TBA"),
                          "platform": a.get("platform", ""), "director": a.get("director", ""),
                          "note": a.get("note", ""), "source": a.get("source", "")})

    out = {"generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "data_source": "TMDB", "films": films}
    with open("films.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(f"Wrote {len(films)} films")


if __name__ == "__main__":
    main()
