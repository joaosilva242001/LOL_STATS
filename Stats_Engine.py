import requests
import time
from collections import defaultdict


def riot_get(session, url):
    while True:
        response = session.get(url)

        if response.status_code == 429:
            time.sleep(2.5)
            continue

        return response


def get_lol_stats(username, tag, API_KEY):
    username = username.strip()
    tag = tag.strip().upper()

    session = requests.Session()
    session.headers.update({
        "X-Riot-Token": API_KEY
    })

    # ---------------- ACCOUNT ----------------

    account_url = f"https://europe.api.riotgames.com/riot/account/v1/accounts/by-riot-id/{username}/{tag}"
    account_response = riot_get(session, account_url)

    if account_response.status_code == 404:
        return "Player not found."

    if account_response.status_code == 401:
        return "Riot API error (401) - Invalid or expired API key."

    if account_response.status_code == 403:
        return "Riot API error (403) - Forbidden."

    if account_response.status_code != 200:
        return f"Riot API error ({account_response.status_code})"

    account_data = account_response.json()

    if "puuid" not in account_data:
        return "Player not found."

    puuid = account_data["puuid"]

    # ---------------- RANK ----------------

    rank_url = f"https://euw1.api.riotgames.com/lol/league/v4/entries/by-puuid/{puuid}"
    rank_response = riot_get(session, rank_url)

    if rank_response.status_code != 200:
        return f"Error getting rank ({rank_response.status_code})"

    rank_data = rank_response.json()
    solo_rank = "Unranked"

    for queue in rank_data:
        if queue["queueType"] == "RANKED_SOLO_5x5":
            solo_rank = f'{queue["tier"]} {queue["rank"]} - {queue["leaguePoints"]} LP'
            break

    # ---------------- GET SOLO MATCHES ----------------

    def get_solo_games(amount):
        games = []
        start = 0

        while len(games) < amount:
            url = f"https://europe.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids?start={start}&count=20"
            response = riot_get(session, url)

            if response.status_code != 200:
                break

            batch = response.json()

            if not batch:
                break

            for match_id in batch:
                match_url = f"https://europe.api.riotgames.com/lol/match/v5/matches/{match_id}"
                match_response = riot_get(session, match_url)

                if match_response.status_code != 200:
                    continue

                match_data = match_response.json()

                if "metadata" not in match_data or "info" not in match_data:
                    continue

                queue_id = match_data["info"]["queueId"]

                # 420 = Ranked Solo/Duo
                if queue_id == 420:
                    games.append(match_data)

                if len(games) >= amount:
                    break

            start += 20

        return games

    solo_games = get_solo_games(20)
    total_games = len(solo_games)

    if total_games == 0:
        return "No ranked solo games found."

    wins = 0
    total_kills = 0
    total_deaths = 0
    total_assists = 0
    total_gold = 0
    total_damage = 0
    total_cs_per_min = 0

    champion_stats = defaultdict(lambda: {"games": 0, "wins": 0})

    for match in solo_games:
        participants = match["metadata"]["participants"]

        if puuid not in participants:
            continue

        player_index = participants.index(puuid)
        player = match["info"]["participants"][player_index]

        champion = player["championName"]
        kills = player["kills"]
        deaths = player["deaths"]
        assists = player["assists"]
        gold = player["goldEarned"]
        damage = player["totalDamageDealtToChampions"]

        cs = player["totalMinionsKilled"] + player.get("neutralMinionsKilled", 0)
        duration_minutes = match["info"]["gameDuration"] / 60
        cs_per_min = cs / duration_minutes if duration_minutes > 0 else 0

        total_kills += kills
        total_deaths += deaths
        total_assists += assists
        total_gold += gold
        total_damage += damage
        total_cs_per_min += cs_per_min

        if player["win"]:
            wins += 1

        champion_stats[champion]["games"] += 1
        if player["win"]:
            champion_stats[champion]["wins"] += 1

    total_games = sum(stats["games"] for stats in champion_stats.values())

    if total_games == 0:
        return "No ranked solo games found."

    winrate = (wins / total_games) * 100
    avg_cs_per_min = total_cs_per_min / total_games
    avg_gold = total_gold / total_games
    avg_damage = total_damage / total_games

    if total_deaths == 0:
        avg_kda = total_kills + total_assists
    else:
        avg_kda = (total_kills + total_assists) / total_deaths

    sorted_champions = sorted(
        champion_stats.items(),
        key=lambda x: x[1]["games"],
        reverse=True
    )

    top_champs = ""
    for champ, stats in sorted_champions[:3]:
        games = stats["games"]
        champ_wins = stats["wins"]
        wr = (champ_wins / games) * 100
        top_champs += f"\n{champ} ({games} games - {wr:.1f}% WR)"

    result = f"""🏆 Rank: {solo_rank}

📊 Last {total_games} Solo Queue Games

Winrate: {winrate:.2f}%
KDA: {avg_kda:.2f}
CS/min: {avg_cs_per_min:.2f}
Damage/game: {avg_damage:.0f}
Gold/game: {avg_gold:.0f}

🔥 Top Champions:{top_champs}
"""

    return result