# Da sind wir wieder: game context

An economics and strategy board game about buying, selling, and improving properties. Players move on a grid instead of a circuit, so each roll gives them a choice of where to land.

Sections 1 to 9 are the agreed rules. Section 10 lists what is still undecided and what the code does until it is decided.

## 1. Board

The board is a 7x7 grid. Each of its 49 squares is one property.

| Property type | Squares | Tier 1 price | Tier 2 price | Tier 3 price |
| --- | --- | --- | --- | --- |
| Residential | 19 | 100 | 160 | 220 |
| Commercial | 8 | 180 | 260 | 340 |
| Industrial | 8 | 220 | 310 | 400 |
| Administrative | 6 | 100 | 160 | 220 |
| Transport terminal | 4 | 140 | 200 | 260 |
| Service | 4 | 140 | 200 | 260 |
| **Total** | **49** | | | |

Every property has a tier, which sets its price and how many credits it pays.

## 2. Turn

1. If the player starts on a transport terminal, they can ride to another one (section 7).
2. The player rolls two three-sided dice (2D3). The roll can set off a random event (section 9).
3. The player moves along the x axis, the y axis, or both. Each die can go to a different axis, or both dice can add up in one direction. With a 2 and a 3, the player can move 2 up and 3 left, or 5 to one side.
4. If another player owns the square, the player pays rent for its houses, or the fare if it is a terminal.
5. The player can buy the property they stand on, if nobody owns it.

After the roll, before or after they move, the player can also improve or sell any properties they own, and sabotage another player (section 8). They must move before they end their turn.

## 3. Round

A round ends when every player has taken a turn. The bank then pays every player 100 credits, whether or not they own anything. Each property also pays its owner credits, based on its tier, buildings, and perks.

Every 4 rounds, each player pays the bank a tax of 15% of the value of each property they own. The value is the price of the land plus what its buildings cost there, before discounts. Perks do not count.

A player who cannot pay rent, a fare, tax, repairs after a sabotage, or a fine goes into debt. The last player left wins.

### Debt

The bank covers the debt with what the player owns, and takes only what the debt needs. The player keeps any change.

1. It sells the player's buildings for 80% of what they cost on that type of land, before discounts.
2. If that is not enough, it mortgages the player's properties for 50% of their price.
3. If everything together does not cover the debt, all of it goes to whoever is owed, and the player is out of the game.

A mortgaged property keeps its owner. It pays no income, charges no rent or fare, and is not taxed. It does not count as a terminal or service its owner has, and nobody can build on it, add perks to it, or sell it. Its owner can pay off the mortgage on their turn, after the roll, for the amount the bank gave plus 10%.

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
| Security | Weakens sabotage on the property by 50% at level 1, 70% at level 2, and 90% at level 3, and makes saboteurs easier to catch | Properties that allow buildings |

## 7. Transport terminals and services

Both pay their owner income by tier, like any property. They allow no buildings or perks.

### Transport terminals

A player who starts their turn on a terminal can ride to any other terminal before rolling, then roll from there. They can ride once per turn.

A player who lands on or rides to another player's terminal pays its owner 20 credits for each terminal that owner has: 20, 40, 60, or 80. Terminals that the player owns, or that nobody owns, are free.

### Services

Each service a player owns lowers the cost of building on their properties by 5%: 5%, 10%, 15%, or 20%. The discount applies after the change for property type in section 5.

## 8. Sabotage

From round 4, a player can secretly pay agents to sabotage the buildings on another player's property. Each turn has a random limit of 1 to 3 sabotages. The first one in a turn costs 100 credits, and each further one in that turn costs 50 more than the one before: 100, 150, 200.

A sabotage strikes at the end of a turn, after a random wait of 2 to 6 turns. Only the turns of players other than the saboteur count, and the wait can run into later rounds. Nobody knows when it will strike, not even the saboteur.

For each sabotage, the player chooses one effect:

| Effect | Without security | Level 1 | Level 2 | Level 3 |
| --- | --- | --- | --- | --- |
| Disruption: the buildings earn less income and rent for 2 rounds | -100% | -50% | -30% | -10% |
| Damage: the owner pays the bank for repairs, as a share of what the buildings cost on that land | 50% | 25% | 15% | 5% |
| Chance that the saboteur is caught | 20% | 35% | 50% | 65% |

Every player learns which property was hit and how. The saboteur stays anonymous unless they are caught. A caught saboteur is named and pays the bank a fine of 200 credits, but the sabotage still takes effect.

Security counts when the agents strike. Buying it later does not shorten or weaken a disruption.

## 9. Random events

Players do not see the chance or the counter behind these events, only the events themselves.

- A personal event affects the player who rolled. Each roll has a 10% chance of one, and only that player sees it.
- A global event affects every player. A counter of everyone's rolls sets one off after 10 to 20 rolls, then starts again with a new random number.

| Event | Effect | Share of events |
| --- | --- | --- |
| Voucher | 30% off the next property, building, perk, or sabotage. The event decides which | 25% |
| Income boost | One property type earns 50% more for 3 rounds | 20% |
| Bonus money | The bank pays 100 credits | 15% |
| Higher tax | The next tax is 50% higher | 20% |
| Repairs | The owner pays 25% of what the buildings cost on that land | 20% |

Repairs hit one property 70% of the time, two or three properties 25% of the time, and all of them 5% of the time. A player who cannot pay for them in full pays what they have and stays in the game.

Events that would change nothing are not drawn. For example, repairs need a property with buildings.

## 10. Open questions

The code needs an answer to each of these to run, so it uses the assumption in the right column. None of them is a final rule.

### Rules

| Question | Assumption in the code |
| --- | --- |
| Do several administrative buildings stack? | Yes. Each one takes 10% off the tax that remains |
| Can a player ride to a terminal if they cannot pay the fare? | No. Riding is optional, so they stay where they are. A player who lands there and cannot pay goes into debt |
| Do services also make perks cheaper? | No. Only buildings |
| What does the bank pay for a property? | Half its price plus half the cost of its buildings on that type of land, before service discounts. Perks add nothing |
| When does sabotage start? | Round 4, once three rounds are complete |
| What if a disruption strikes a property that is already disrupted? | The new one replaces it and lasts 2 rounds. They do not add up |
| Do sabotages still strike if the saboteur goes out first? | Yes. The agents are already paid |
| What does a disruption leave alone? | Income from the land's tier, the boost its factories give to stores elsewhere, and the tax cut from administrative buildings |
| Can players see each other's credits? | They should not, because a drop during a turn would give a saboteur away. The user interface must hide them |
| What if the target is sold, or its owner goes out, before the agents strike? | Nothing happens, and the saboteur does not get the money back |
| When is a voucher used? | Automatically on the next purchase of its kind. It does not expire, and a player can hold several |
| Do event discounts and boosts add up with others? | A voucher applies after every other discount. A second boost for the same property type restarts the 3 rounds, and a second higher tax before the next tax changes nothing |
| Does Security reduce repairs from random events? | No. It only works against sabotage |
| Can players trade with each other? | No. They sell to the bank |
| What happens at the edge of the board? | Moves that leave the board are not allowed. Every square still has a legal move for every roll |
| Where do players start? | On the center square |
| How are property types and tiers placed? | At random in each game |
| Which goods cover a debt first? | The cheapest building that covers what is missing, or else the most valuable one, and so on. Properties follow the same order once no buildings are left |
| Can a player mortgage a property by choice? | No. Only a debt does it |
| What happens to the credits and properties of a player who goes out? | Everything goes to the debt. Their properties return to the bank without buildings or perks |
| What if everyone left goes out on the same tax? | Nobody wins |
| How many people can play? | The engine takes two or more. Online rooms take 2 to 4, and 3 or more keeps saboteurs anonymous |
| Can players see each other's Security levels? | No. Only the owner sees them. The rent of a disrupted property can still give them away |
| What if a player gives up? | Their properties return to the bank without buildings or perks |

### Numbers

These values are placeholders and live in `game/balance.py`: starting credits, the income every player gets each round, number of tiers, income per tier, the tax percentage, resale percentage, building limit per property, the mortgage percentage and its interest, and the cost, rent, and income of each building and perk. Sabotage adds its first round, its cost and increase, the fine, the chances of being caught, how long a disruption lasts, and the share paid for repairs. Random events add their chances and the size of each effect; how often each one is drawn is in `game/events.py`.
