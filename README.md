# Da-sind-wir-wieder
Strategy and economy game, or the attempt of one 

The rules and open design questions are in [Context.md](Context.md).

## Architecture

The rules engine is plain Python (3.10 or newer) with no dependencies and no user interface.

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

## Tests

```sh
python3 -m unittest
```
