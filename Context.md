# Da sind wir wieder: game context

An economics and strategy board game about buying, selling, and improving properties. Players move on a grid instead of a circuit, so each roll gives them a choice of where to land.

Sections 1 to 6 are the agreed rules. Section 7 lists what is still undecided and what the code does until it is decided.

## 1. Board

The board is a 7x7 grid. Each of its 49 squares is one property.

| Property type | Squares |
| --- | --- |
| Residential | 19 |
| Commercial | 8 |
| Industrial | 8 |
| Administrative | 6 |
| Transport terminal | 4 |
| Service | 4 |
| **Total** | **49** |

Every property has a tier, which sets how many credits it pays.

## 2. Turn

1. The player rolls two three-sided dice (2D3).
2. The player moves along the x axis, the y axis, or both. Each die can go to a different axis, or both dice can add up in one direction. With a 2 and a 3, the player can move 2 up and 3 left, or 5 to one side.
3. If another player owns the square and it has houses, the player pays rent.
4. The player can buy the property they stand on, if nobody owns it. They can also improve or sell any properties they own.

## 3. Round

A round ends when every player has taken a turn. Each property then pays its owner credits, based on its tier, buildings, and perks.

Every 4 rounds, each player pays the bank a tax for each property they own.

A player who cannot pay rent or tax is out of the game. The last player left wins.

## 4. Buildings

| Building | Effect |
| --- | --- |
| House | Charges rent to other players who land on the property |
| Store | Pays its owner credits each round |
| Factory | Pays its owner credits each round and boosts the owner's stores |
| Administrative building | Lowers the tax on all of its owner's properties by 10% |

The factory boost shrinks by 2 percentage points after every 4 factories:

| Factories owned | Each one adds | Total boost at the end of the row |
| --- | --- | --- |
| 1 to 4 | 10% | 40% |
| 5 to 8 | 8% | 72% |
| 9 to 12 | 6% | 96% |
| 13 to 16 | 4% | 112% |
| 17 to 20 | 2% | 120% |
| 21 or more | 0% | 120% |

For example, 5 factories give 4 x 10% + 1 x 8% = 48%, and 9 factories give 4 x 10% + 4 x 8% + 1 x 6% = 78%.

## 5. Building costs by property type

The property type changes the base cost of each building.

| Property type | House | Store | Factory | Administrative building |
| --- | --- | --- | --- | --- |
| Residential | -25% | +25% | +75% | +25% |
| Commercial | +10% | -25% | +100% | +25% |
| Industrial | +100% | +25% | -50% | +25% |
| Administrative | +25% | +25% | +150% | -25% |

## 6. Perks

| Perk | Effect | Available on |
| --- | --- | --- |
| Luxury finishes | +25% rent on the property | Properties that allow buildings |
| Improved logistics | +5% income on the property | Commercial and industrial |

## 7. Open questions

The code needs an answer to each of these to run, so it uses the assumption in the right column. None of them is a final rule.

### Rules

| Question | Assumption in the code |
| --- | --- |
| Do several administrative buildings stack? | Yes. Each one takes 10% off the tax that remains |
| What do transport terminals and services do? | They can be owned and pay income by tier, but allow no buildings or perks |
| Can players trade with each other? | No. They sell to the bank |
| What happens at the edge of the board? | Moves that leave the board are not allowed. Every square still has a legal move for every roll |
| Where do players start? | On the center square |
| How are property types and tiers placed? | At random in each game |
| What happens to the credits and properties of a player who goes out? | They pay what they have. Their properties return to the bank without buildings or perks |
| What if everyone left goes out on the same tax? | Nobody wins |
| How many people can play? | Two or more |

### Numbers

These values are placeholders and live in `game/balance.py`: starting credits, number of tiers, price and income per tier, tax, resale percentage, building limit per property, and the cost, rent, and income of each building and perk.
