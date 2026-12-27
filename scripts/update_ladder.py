#!/usr/bin/env python3
"""Récupère le dernier Kia MVP Ladder de NBA.com et écrit mvp-ladder.json.

Lancé chaque semaine par GitHub Actions (voir .github/workflows/mvp-ladder.yml).
Si la page ne peut pas être lue ou si sa structure a changé, le script s'arrête
avec une erreur et NE TOUCHE PAS au fichier existant.
"""
import datetime as dt
import json
import re
import sys

import requests
from bs4 import BeautifulSoup

OUT = "mvp-ladder.json"
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"),
    "Accept-Language": "en-US,en;q=0.9",
}
ABBR = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
FULL = ["january", "february", "march", "april", "may", "june", "july", "august",
        "september", "october", "november", "december"]
FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
      "septembre", "octobre", "novembre", "décembre"]
LABELS = {"points": "Pts", "rebounds": "Reb", "assists": "Pas", "blocks": "Contres", "steals": "Int"}

# nom d'équipe -> (id NBA, couleur principale)
TEAMS = {
    "Atlanta Hawks": (1610612737, "c8102e"), "Boston Celtics": (1610612738, "007a33"),
    "Cleveland Cavaliers": (1610612739, "860038"), "New Orleans Pelicans": (1610612740, "0c2340"),
    "Chicago Bulls": (1610612741, "ce1141"), "Dallas Mavericks": (1610612742, "00538c"),
    "Denver Nuggets": (1610612743, "0e2240"), "Golden State Warriors": (1610612744, "1d428a"),
    "Houston Rockets": (1610612745, "ce1141"), "LA Clippers": (1610612746, "c8102e"),
    "Los Angeles Lakers": (1610612747, "552583"), "Miami Heat": (1610612748, "98002e"),
    "Milwaukee Bucks": (1610612749, "00471b"), "Minnesota Timberwolves": (1610612750, "236192"),
    "Brooklyn Nets": (1610612751, "1f1f1f"), "New York Knicks": (1610612752, "006bb6"),
    "Orlando Magic": (1610612753, "0077c0"), "Indiana Pacers": (1610612754, "002d62"),
    "Philadelphia 76ers": (1610612755, "006bb6"), "Phoenix Suns": (1610612756, "1d1160"),
    "Portland Trail Blazers": (1610612757, "e03a3e"), "Sacramento Kings": (1610612758, "5a2d81"),
    "San Antonio Spurs": (1610612759, "1f1f1f"), "Oklahoma City Thunder": (1610612760, "007ac1"),
    "Toronto Raptors": (1610612761, "ce1141"), "Utah Jazz": (1610612762, "002b5c"),
    "Memphis Grizzlies": (1610612763, "5d76a9"), "Washington Wizards": (1610612764, "002b5c"),
    "Detroit Pistons": (1610612765, "c8102e"), "Charlotte Hornets": (1610612766, "1d1160"),
}


def candidate_urls(day: dt.date):
    a, f, d, y = ABBR[day.month - 1], FULL[day.month - 1], day.day, day.year
    base = "https://www.nba.com/news/kia-mvp-ladder-"
    return [
        f"{base}{a}-{d}-{y}",
        f"{base}{f}-{d}-{y}-edition",
        f"{base}{f}-{d}-{y}",
        f"{base}{a}-{d}-{y}-edition",
    ]


def find_latest(today: dt.date, days_back: int = 10):
    """Cherche l'édition la plus récente publiée dans les `days_back` derniers jours."""
    errors = []
    for i in range(days_back + 1):
        day = today - dt.timedelta(days=i)
        for url in candidate_urls(day):
            try:
                r = requests.get(url, headers=HEADERS, timeout=30)
            except requests.RequestException as e:
                errors.append(f"{url}: {e}")
                continue
            if r.status_code == 200 and "Season stats" in r.text:
                return day, url, r.text
            errors.append(f"{url}: HTTP {r.status_code}")
    sys.exit("Aucune édition trouvée. Derniers essais :\n" + "\n".join(errors[-8:]))


STAT_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(points?|pts|ppg|rebounds?|rpg|reb|assists?|apg|ast|blocks?|bpg|blk|steals?|spg|stl)\b",
    re.I)
KIND = {"p": "points", "r": "rebounds", "a": "assists", "b": "blocks", "s": "steals"}
STOP_RE = re.compile(r"game of the week|last week|key stat", re.I)


def season_stats(a):
    """Lit les 3 statistiques qui suivent le lien « Season stats », quelle que soit la mise en page."""
    buf = ""
    for t in a.find_all_next(string=True, limit=120):
        buf += " " + t.strip()
        cut = STOP_RE.split(buf)[0]
        found = STAT_RE.findall(cut)
        if len(found) >= 3:
            return [[v, LABELS[KIND[k[0].lower()]]] for v, k in found[:3]], cut
        if len(cut) < len(buf) or len(buf) > 600:
            break
    return [], re.sub(r"\s+", " ", buf)[:200]


def last_week(a):
    """Lit le rang de la semaine précédente (None si « Not ranked »)."""
    buf = ""
    for t in a.find_all_next(string=True, limit=20):
        buf += " " + t.strip()
        m = re.search(r"No\.\s*(\d+)", buf)
        if m:
            return int(m.group(1))
        if re.search(r"not\s+ranked|unranked", buf, re.I) or len(buf) > 120:
            return None
    return None


def parse(html: str):
    soup = BeautifulSoup(html, "html.parser")

    # 1) titres "1. Victor Wembanyama, San Antonio Spurs"
    heads = {}
    for h in soup.find_all(["h1", "h2", "h3", "h4"]):
        m = re.match(r"^(\d{1,2})\.\s*(.+)$", h.get_text(" ", strip=True))
        if not m:
            continue
        rank = int(m.group(1))
        if 1 <= rank <= 10 and rank not in heads:
            body = m.group(2)
            if " logo " in body:  # texte alternatif du logo d'équipe
                body = body.split(" logo ", 1)[1]
            if "," not in body:
                continue
            name, team = body.rsplit(",", 1)
            heads[rank] = (name.strip(), team.strip())

    # 2) liens "Season stats" et "Last week"
    stat_links = [a for a in soup.find_all("a")
                  if re.match(r"^\s*season stats", a.get_text(" ", strip=True), re.I)]
    week_links = [a for a in soup.find_all("a")
                  if re.match(r"^\s*last week", a.get_text(" ", strip=True), re.I)]

    if len(heads) != 10 or len(stat_links) < 10 or len(week_links) < 10:
        sys.exit(f"Structure inattendue : {len(heads)} titres, {len(stat_links)} liens stats, "
                 f"{len(week_links)} liens 'Last week' (10 attendus). Fichier non modifié.")

    players = []
    for rank in range(1, 11):
        name, team = heads[rank]
        a, w = stat_links[rank - 1], week_links[rank - 1]

        pid = re.search(r"/player/(\d+)", a.get("href", ""))
        if not pid:
            sys.exit(f"Identifiant NBA introuvable pour {name}.")

        stats, stats_txt = season_stats(a)
        if len(stats) < 3:
            sys.exit(f"Statistiques illisibles pour {name} : {stats_txt!r}\nHTML autour du lien : {str(a.parent)[:300]!r}")

        prev = last_week(w)

        tid, color = TEAMS.get(team) or next(
            (v for k, v in TEAMS.items() if team in k or k in team), (0, "334155"))
        if tid == 0:
            print(f"Attention : équipe inconnue « {team} »", file=sys.stderr)

        players.append({"n": name, "t": team, "tid": tid, "pid": int(pid.group(1)), "c": color,
                        "prev": prev, "s": stats})
    return players


def main():
    day, url, html = find_latest(dt.date.today())
    players = parse(html)
    data = {
        "date": day.isoformat(),
        "label": f"{day.day} {FR[day.month - 1]} {day.year}",
        "source": url,
        "players": players,
    }
    try:
        with open(OUT, encoding="utf-8") as f:
            if json.load(f) == data:
                print("Déjà à jour :", data["label"])
                return
    except (OSError, ValueError):
        pass
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("Mis à jour :", data["label"], "-", url)


if __name__ == "__main__":
    main()
