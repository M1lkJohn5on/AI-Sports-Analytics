import requests
from datetime import datetime
from collections import defaultdict, Counter
from statistics import mode, StatisticsError
import os

# Configuration
API_KEY = 'ODDS API KEY'
SPORT = 'baseball_mlb'
TARGET_BOOKS = {'fanduel', 'draftkings', 'betmgm', 'caesars', 'pinnacle'}
MIN_BOOKS_AGREE = 2
MIN_ODDS = -128

# MLB Player Props Markets (Primary & Alternate)
PLAYER_PROPS_MARKETS = {
    'batter_home_runs',
    'batter_first_home_run',
    'batter_hits',
    'batter_total_bases',
    'batter_rbis',
    'batter_runs_scored',
    'batter_hits_runs_rbis',
    'batter_singles',
    'batter_doubles',
    'batter_triples',
    'batter_walks',
    'batter_strikeouts',
    'batter_stolen_bases',
    'pitcher_strikeouts',
    'pitcher_record_a_win',
    'pitcher_hits_allowed',
    'pitcher_walks',
    'pitcher_earned_runs',
    'pitcher_outs',
    'batter_total_bases_alternate',
    'batter_home_runs_alternate',
    'batter_hits_alternate',
    'batter_rbis_alternate',
    'pitcher_hits_allowed_alternate',
    'pitcher_walks_alternate',
    'pitcher_strikeouts_alternate'
}

# For PrizePicks checking
PRIZEPICKS_BOOK = 'prizepicks'
FIXED_PAYOUT_MULTIPLIER = {'over': 1.0, 'under': 1.0}


def get_event_details(team1, team2):
    """
    Retrieves event details for a matchup containing both team1 and team2.
    """
    url = f'https://api.the-odds-api.com/v4/sports/{SPORT}/events'
    params = {'apiKey': API_KEY}
    response = requests.get(url, params=params)
    events = response.json()
    for event in events:
        if team1 in (event['home_team'], event['away_team']) and team2 in (event['home_team'], event['away_team']):
            return event['id'], event['home_team'], event['away_team'], event['commence_time']
    return None, None, None, None


def get_live_odds(event_id):
    """
    Retrieves live odds for the specified event_id.
    """
    url = f'https://api.the-odds-api.com/v4/sports/{SPORT}/events/{event_id}/odds'
    params = {
        'apiKey': API_KEY,
        'regions': 'us',
        'markets': ','.join(PLAYER_PROPS_MARKETS),
        'oddsFormat': 'american',
        'bookmakers': ','.join(TARGET_BOOKS)
    }
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        print(f"Tokens Remaining: {response.headers.get('x-requests-remaining', 'N/A')}")
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"API Error: {e}")
        return None


def aggregate_all_props(api_data, game_id):
    """
    Aggregates outcomes for all MLB player props from the target sportsbooks.
    For each unique (player, prop_type) combination, it collects "over" and "under" outcomes,
    determines the consensus (most common) stat line, and records odds from each sportsbook
    when their offered line matches the consensus.
    """
    aggregated = {}  # key: (player, prop_type) -> {'lines': [], 'over': {}, 'under': {}}

    for bookmaker in api_data.get('bookmakers', []):
        book_key = bookmaker.get('key', '').lower()
        if book_key not in TARGET_BOOKS:
            continue
        for market in bookmaker.get('markets', []):
            market_key = market.get('key', '').lower()
            if market_key not in PLAYER_PROPS_MARKETS:
                continue
            outcomes = market.get('outcomes', [])
            # For Pinnacle, adjust odds if needed.
            convert_pinnacle = False
            if book_key == 'pinnacle' and outcomes and all(o.get('price', 0) > 0 for o in outcomes):
                convert_pinnacle = True

            for outcome in outcomes:
                player = outcome.get('description', 'Unknown Player')
                name_field = outcome.get('name', '').lower()
                if 'over' in name_field:
                    side = 'over'
                elif 'under' in name_field:
                    side = 'under'
                else:
                    continue  # Skip if side cannot be determined.

                odds = outcome.get('price', 0)
                if book_key == 'pinnacle' and convert_pinnacle and odds > 0:
                    if odds >= 2.0:
                        odds = int((odds - 1) * 100)
                    else:
                        odds = int(-100 / (odds - 1))

                line_value = outcome.get('point', None)

                key = (player, market_key)
                if key not in aggregated:
                    aggregated[key] = {'lines': [], 'over': {}, 'under': {}}
                if line_value is not None:
                    aggregated[key]['lines'].append(line_value)
                aggregated[key][side][book_key] = {'odds': odds, 'line': line_value}

    output = []
    for (player, prop_type), data in aggregated.items():
        if data['lines']:
            try:
                consensus_line = mode(data['lines'])
            except StatisticsError:
                consensus_line = Counter(data['lines']).most_common(1)[0][0]
        else:
            consensus_line = None

        row = {
            'game_id': game_id,
            'player': player,
            'prop_type': prop_type,
            'line': consensus_line
        }
        for book in TARGET_BOOKS:
            # For over outcomes
            if book in data['over'] and data['over'][book]['line'] == consensus_line:
                row[f"{book}_odds_over"] = data['over'][book]['odds']
            else:
                row[f"{book}_odds_over"] = None
            # For under outcomes
            if book in data['under'] and data['under'][book]['line'] == consensus_line:
                row[f"{book}_odds_under"] = data['under'][book]['odds']
            else:
                row[f"{book}_odds_under"] = None
        output.append(row)
    return output


def analyze_odds(api_data):
    """
    Filters outcomes from the API data to only those with odds at or below MIN_ODDS.
    Returns a list of outcomes with player, prop type, side, odds, point value, and sportsbook.
    """
    results = []
    for bookmaker in api_data.get('bookmakers', []):
        book_key = bookmaker.get('key', '').lower()
        if book_key not in TARGET_BOOKS:
            continue
        for market in bookmaker.get('markets', []):
            market_key = market.get('key', '').lower()
            if market_key not in PLAYER_PROPS_MARKETS:
                continue
            outcomes = market.get('outcomes', [])
            convert_pinnacle = False
            if book_key == 'pinnacle' and outcomes and all(o.get('price', 0) > 0 for o in outcomes):
                convert_pinnacle = True
            for outcome in outcomes:
                player_name = outcome.get('description', 'Unknown Player')
                odds = outcome.get('price', 0)
                if book_key == 'pinnacle' and convert_pinnacle and odds > 0:
                    if odds >= 2.0:
                        odds = int((odds - 1) * 100)
                    else:
                        odds = int(-100 / (odds - 1))
                point_value = outcome.get('point', 0)
                side = 'over' if 'over' in outcome.get('name', '').lower() else 'under'
                if odds <= MIN_ODDS:
                    results.append({
                        'player': player_name,
                        'prop_type': market_key,
                        'side': side,
                        'odds': odds,
                        'point': point_value,
                        'book': bookmaker['title']
                    })
    return results


def filter_consensus(picks):
    """
    For each unique (player, prop_type) and side (over/under), if at least MIN_BOOKS_AGREE provide the outcome,
    the consensus (mode) of the odds and line is used.
    """
    consensus_picks = defaultdict(lambda: {'over': [], 'under': []})
    for pick in picks:
        consensus_picks[(pick['player'], pick['prop_type'])][pick['side']].append(pick)
    final_picks = []
    for (player, prop), sides in consensus_picks.items():
        for direction in ['over', 'under']:
            if len(sides[direction]) >= MIN_BOOKS_AGREE:
                odds_values = [p['odds'] for p in sides[direction]]
                point_values = [p['point'] for p in sides[direction]]
                try:
                    mode_odds = mode(odds_values)
                except StatisticsError:
                    mode_odds = Counter(odds_values).most_common(1)[0][0]
                try:
                    mode_point = mode(point_values)
                except StatisticsError:
                    mode_point = Counter(point_values).most_common(1)[0][0]
                book_odds = [{'book': p['book'], 'odds': p['odds']} for p in sides[direction]]
                final_picks.append({
                    'player': player,
                    'prop_type': prop,
                    'side': direction,
                    'mode_odds': mode_odds,
                    'book_odds': book_odds,
                    'mode_point': mode_point,
                })
    return final_picks


def get_prizepicks_lines(event_id):
    """
    Retrieves PrizePicks odds for the given event_id.
    """
    url = f'https://api.the-odds-api.com/v4/sports/{SPORT}/events/{event_id}/odds'
    params = {
        'apiKey': API_KEY,
        'regions': 'us',
        'markets': ','.join(PLAYER_PROPS_MARKETS),
        'oddsFormat': 'american',
        'bookmakers': PRIZEPICKS_BOOK
    }
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"PrizePicks API Error: {e}")
        return None


def check_prizepicks_fixed_payout(event_id, props):
    """
    Checks PrizePicks for each prop in props.
    A PrizePicks outcome qualifies if it matches on player, prop type, and consensus line,
    and if both the “over” and “under” outcomes have equal odds (indicating a fixed payout).
    Additionally, if the PrizePicks line is bumped upward by 0.5 (e.g. consensus 17.5 vs PrizePicks 18)
    it is still accepted and flagged as 'bumped'.
    Also, the favored direction is recorded from the consensus (the side supported by at least two books).
    """
    prizepicks_data = get_prizepicks_lines(event_id)
    if not prizepicks_data:
        return []

    prizepicks_picks = []
    for prop in props:
        player = prop['player']
        prop_type = prop['prop_type']
        try:
            consensus_line = float(prop['mode_point'])
        except (ValueError, TypeError):
            continue
        # Record the favored direction from the consensus pick.
        favored_direction = prop['side']
        book_odds = prop['book_odds']

        for bookmaker in prizepicks_data.get('bookmakers', []):
            if bookmaker.get('key') != PRIZEPICKS_BOOK:
                continue
            for market in bookmaker.get('markets', []):
                if market.get('key') != prop_type:
                    continue
                # Gather outcomes for the given player.
                outcomes_for_player = [outcome for outcome in market.get('outcomes', []) if outcome.get('description') == player]
                if len(outcomes_for_player) < 2:
                    continue
                over_outcome = None
                under_outcome = None
                for outcome in outcomes_for_player:
                    if 'over' in outcome.get('name', '').lower():
                        over_outcome = outcome
                    elif 'under' in outcome.get('name', '').lower():
                        under_outcome = outcome
                if not (over_outcome and under_outcome):
                    continue
                # Both outcomes must have equal price for a fixed payout.
                if over_outcome.get('price') != under_outcome.get('price'):
                    continue
                try:
                    prize_line = float(over_outcome.get('point'))
                except (ValueError, TypeError):
                    continue

                bumped = False
                # Exact match
                if abs(prize_line - consensus_line) < 1e-9:
                    bumped = False
                # Allow bumped if PrizePicks line is exactly 0.5 higher and consensus ends in .5
                elif abs(prize_line - (consensus_line + 0.5)) < 1e-9 and (consensus_line * 10) % 10 == 5:
                    bumped = True
                else:
                    continue

                pick = {
                    'player': player,
                    'prop_type': prop_type,
                    'favored_direction': favored_direction,
                    'side': 'both',  # Both sides have equal payout.
                    'mode_point': consensus_line,
                    'prize_line': prize_line,
                    'book_odds': book_odds,
                    'payout_multiplier': FIXED_PAYOUT_MULTIPLIER['over'],
                    'bumped': bumped
                }
                prizepicks_picks.append(pick)
    return prizepicks_picks


def print_results(results, game_date, home_team, away_team):
    if not results:
        print("No qualified player props found")
        return
    print(f"Game Date: {game_date}, Matchup: {home_team} vs {away_team}")
    for prop in results:
        print(f"{prop['player']} - {prop['prop_type']} (Both sides fixed payout)")
        print(f"  - Consensus Line: {prop['mode_point']} (PrizePicks Line: {prop['prize_line']})", end='')
        if prop.get('bumped'):
            print(" [Bumped]")
        else:
            print()
        print(f"  - Favored Direction (by at least 2 books): {prop.get('favored_direction', 'N/A')}")
        if 'book_odds' in prop:
            print("  - Sportsbooks with Odds ≤ -128:")
            for book in prop['book_odds']:
                print(f"    • {book['book']}: {book['odds']}")
        print(f"  - PrizePicks Payout Multiplier: x{prop['payout_multiplier']}")


if __name__ == "__main__":
    # Define MLB teams for the matchup (example: New York Yankees vs. Boston Red Sox)
    team1, team2 = "NAME1", "NAME2"
    event_id, home_team, away_team, game_date = get_event_details(team1, team2)

    if event_id:
        print(f"Fetching live odds for {home_team} vs {away_team} on {game_date}...")
        api_data = get_live_odds(event_id)
        if api_data:
            print("Aggregating all player prop outcomes...")
            aggregated_props = aggregate_all_props(api_data, event_id)
            if not aggregated_props:
                print("No player prop outcomes found for aggregation.")

            print("Analyzing data for props with odds ≤ -128 that meet consensus...")
            raw_picks = analyze_odds(api_data)
            final_picks = filter_consensus(raw_picks)

            print("Checking PrizePicks for fixed payout props (equal over & under odds required)...")
            prizepicks_picks = check_prizepicks_fixed_payout(event_id, final_picks)
            print_results(prizepicks_picks, game_date, home_team, away_team)
        else:
            print("Failed to retrieve data from API")
    else:
        print("Event details not found for the given matchup")