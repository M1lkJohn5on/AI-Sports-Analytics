# AI Sports Analytics

**AI-assisted Python projects for exploring MLB and NBA player-prop data.**

This repository contains two experimental scripts that retrieve player-prop odds through [The Odds API](https://the-odds-api.com/), organize information from multiple sportsbooks, apply configurable filtering rules, and attempt to compare qualifying lines with PrizePicks data.

I developed these projects with the assistance of generative AI, using it to translate the project goals into Python code and build the data-processing workflow. These are **rules-based analytics scripts**, not machine-learning models trained to predict sporting outcomes.

## Projects

| `MLB.py` | Analyzes MLB player props, including batting and pitching markets. |
| `NBA.py` | Analyzes NBA player props, including points, rebounds, assists, combinations, and three-pointers. |
| `requirements.txt` | Lists the external Python dependency (`requests`). |
| `.gitignore` | Excludes virtual environments, caches, and common local credential files from Git tracking. |

## How the scripts work

1. **Find a matchup.** Look up an upcoming game using the two team names provided in the script.
2. **Retrieve player props.** Request supported markets from a configurable selection of sportsbooks (FanDuel, DraftKings, BetMGM, Caesars, and Pinnacle).
3. **Process odds.** Organize player names, prop types, lines, over/under directions, and quoted prices.
4. **Apply filters.** Select outcomes meeting the configured American-odds threshold (currently `-128` or lower) and look for at least two qualifying sportsbook entries.
5. **Compare with PrizePicks.** Attempt to find matching player and prop lines, including a limited +0.5 line adjustment recognized by the code.
6. **Print results.** Display qualifying comparisons in the terminal when the required data is available.

The key settings in each script include `TARGET_BOOKS`, `MIN_BOOKS_AGREE`, `MIN_ODDS`, and `PLAYER_PROPS_MARKETS`. Actual available markets and bookmakers depend on the API response and account access.

## Requirements

- Python 3
- An account and valid API key for [The Odds API](https://the-odds-api.com/)
- Access to the requested game, sportsbook, and player-prop markets
- The `requests` package (listed in `requirements.txt`)

## Setup and usage

### 1. Download the project and install dependencies

Open a terminal in the repository folder. For **Windows PowerShell**:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If VS Code uses a different Python installation, choose the interpreter in `.venv` under **Python: Select Interpreter**.

### 2. Enter your API key

In **both** `MLB.py` and `NBA.py`, find this line near the top:

```python
API_KEY = 'ODDS API KEY'
```

To run either script **on your own computer**, replace `ODDS API KEY` with your valid key from [The Odds API](https://the-odds-api.com/), keeping the quotation marks:

```python
API_KEY = 'YOUR_ACTUAL_API_KEY'
```

**Security:** This is a simple way to test the scripts locally, but **never upload or commit either script while a real API key is inside it**. Restore `API_KEY = 'ODDS API KEY'` before pushing changes to GitHub. `.gitignore` cannot hide secrets inside tracked `.py` files. Revoke and replace any keys that were previously exposed.

### 3. Select a matchup

Near the bottom of each script, set the team names in:

```python
team1, team2 = "TEAM ONE", "TEAM TWO"
```

Replace those examples with the **exact full names** used by the API for an upcoming game. `MLB.py` currently contains placeholders; `NBA.py` contains an example matchup. If no matching upcoming event is returned, the script may print `Event details not found for the given matchup`.

### 4. Run either script

```powershell
.\.venv\Scripts\python.exe MLB.py
.\.venv\Scripts\python.exe NBA.py
```

Run them separately. You may need to update the matchup as schedules change.

## Development approach

These projects are examples of **AI-assisted programming**. I used generative AI to help build Python workflows for retrieving API data, processing structured responses, applying comparison criteria, and producing terminal output.

The code should be evaluated as an exploratory project rather than evidence of independently written software or a trained predictive model.

## Current limitations and future improvements

- **Matchup and API dependence:** A script cannot analyze an event that the API does not return, and some markets or books may be unavailable.
- **Consensus accuracy:** The current filtering code can count sportsbooks quoting *different statistical lines* toward the same directional consensus. A future revision should require agreement on the exact line and verify unique bookmakers.
- **Odds conversion:** The special-case Pinnacle conversion should be validated against the format returned by the API to avoid incorrect price conversions.
- **PrizePicks data:** Availability and format must be checked; matching displayed odds does not by itself establish a particular payout structure.
- **Testing:** The scripts need repeatable tests using saved sample responses and explicit expected results before their outputs can be considered reliable.
- **Configuration:** Future improvements could include command-line matchup selection, clearer error handling, and secure environment-based configuration by default.

**Disclaimer:** These scripts are for technical learning and data exploration. They do not establish predictive accuracy, guaranteed results, or profitability.
