"""Placeholder numbers that Context.md does not define yet. Tune them here.

Numbers that Context.md does define live next to the rule that uses them.
"""

STARTING_CREDITS = 1500

ROUND_INCOME = 100  # For every player, with or without properties.

# Indexed by tier.
PROPERTY_INCOME = {1: 10, 2: 20, 3: 30}

TAX_PERCENT = 15  # Of the value of each property.
RESALE_PERCENT = 50
MAX_BUILDINGS_PER_PROPERTY = 4
MORTGAGE_PERCENT = 50  # Of the property's price.
MORTGAGE_INTEREST_PERCENT = 10

HOUSE_COST = 100
HOUSE_RENT = 40
STORE_COST = 120
STORE_INCOME = 20
FACTORY_COST = 200
FACTORY_INCOME = 30
ADMINISTRATIVE_BUILDING_COST = 160

LUXURY_FINISHES_COST = 100
IMPROVED_LOGISTICS_COST = 80
SECURITY_COST_PER_LEVEL = 60

SABOTAGE_FIRST_ROUND = 4
SABOTAGE_COST = 100
SABOTAGE_COST_INCREASE = 50
SABOTAGE_FINE = 200
# Indexed by the target's security level.
CAUGHT_PERCENT = (20, 35, 50, 65)

PERSONAL_EVENT_PERCENT = 10  # Chance on each roll.
GLOBAL_EVENT_ROLLS = (10, 20)  # Rolls between events, counting every player's.
VOUCHER_PERCENT = 30
EVENT_BOOST_PERCENT = 50
EVENT_BOOST_ROUNDS = 3
EVENT_BONUS = 100
EVENT_TAX_PERCENT = 50
EVENT_REPAIR_PERCENT = 25
DISRUPTION_ROUNDS = 2
REPAIR_PERCENT = 50
