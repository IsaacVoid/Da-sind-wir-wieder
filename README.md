# Da-sind-wir-wieder
Strategy and economy game, or the attempt of one 

The rules and open design questions are in [Context.md](Context.md).

## Architecture

The rules engine is plain Python (3.10 or newer) with no dependencies and no user interface.

| Class | Responsibility |
| --- | --- |
| `Game` | Runs turns, rounds, taxes, and bankruptcy. A user interface calls only this class to act |
| `Board` | Holds the 49 squares and finds where a roll can take a player |
| `Economy` | Calculates income and tax, which depend on several properties |
| `Property` | Holds the owner, tier, buildings, and perks, and calculates its rent. One subclass per property type sets its building costs and perks |
| `Building` | States cost, rent, and income. One subclass per building |
| `Player` | Holds credits and position |

To add a building, subclass `Building` and list it in the `build_cost_change` of each property type that allows it. To add a property type, subclass `Property` and give it squares in `Board.PROPERTY_COUNTS`. To tune the game, edit `game/balance.py`.

## Tests

```sh
python3 -m unittest
```
