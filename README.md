# Da-sind-wir-wieder
Strategy and economy game, or the attempt of one 

The rules and open design questions are in [Context.md](Context.md).

## Architecture

The rules engine in `game/` is plain Python (3.10 or newer) with no dependencies and no user interface.

| Class | Responsibility |
| --- | --- |
| `Game` | Runs turns, rounds, taxes, sabotage, random events, and bankruptcy. A user interface calls only this class to act |
| `Board` | Holds the 49 squares and finds where a roll can take a player |
| `Economy` | Calculates rent, building costs, income, and tax when they depend on several properties |
| `Property` | Holds the owner, tier, buildings, and perks. One subclass per property type sets its prices, building costs, and perks |
| `Building` | States cost, rent, and income. One subclass per building |
| `RandomEvent` | Changes one player or all of them. One subclass per event |
| `Player` | Holds credits, position, and the effects of random events |

`view_for` in `game/view.py` turns a game into what one player may see. A user interface must show players only that.

To add a building, subclass `Building` and list it in the `build_cost_change` of each property type that allows it. To add a property type, subclass `Property` and give it squares in `Board.PROPERTY_COUNTS`. To add a random event, subclass `RandomEvent` and list it in `EVENT_TYPES`. To tune the game, edit `game/balance.py`; property prices are in `game/properties.py`.

## Online server

`server/` puts the engine behind a web server, so each player uses their own device.

| File | Responsibility |
| --- | --- |
| `server/rooms.py` | Joining, starting, checking each action, and playing for absent players |
| `server/storage.py` | Saves every room in one SQLite file after each change |
| `server/app.py` | Connects browsers to rooms and sends each player their own view |

The page is in `web/`. Its words are in `web/text/`, one file per language, and each player picks their own.

Install and run it with Python 3.10 or newer:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn server.app:app --ws-max-size 4096
```

Run one process only, because the rooms live in its memory. Set `DATABASE` to choose where the SQLite file goes. An update that changes the engine's classes can drop games in progress.

### Hosting on Fly.io

`Dockerfile` builds the server, and `fly.toml` runs it on one small machine that is always on, with a 1 GB volume for the SQLite file. After `fly auth login`:

```sh
fly apps create da-sind-wir-wieder   # Only once
fly deploy --ha=false
```

`--ha=false` keeps it to one machine, because two would not share their rooms. Players reconnect on their own after an update.

## Tests

```sh
.venv/bin/python -m unittest
```
