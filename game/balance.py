"""Placeholder numbers that Context.md does not define yet. Tune them here.

Numbers that Context.md does define live next to the rule that uses them.
"""

STARTING_CREDITS = 1500

ROUND_INCOME = 100  # For every player, with or without properties.

# Indexed by tier.
PROPERTY_INCOME = {1: 10, 2: 20, 3: 30}
LAND_RENT_PERCENT = 10  # Of the property's price, except on residential land.

TAX_PERCENT = 15  # Of the value of each property.
RESALE_PERCENT = 50
BUILD_FIRST_ROUND = 6
CONSTRUCTION_ROUNDS = 1  # For houses and stores.
ADMINISTRATIVE_BUILDING_CONSTRUCTION_ROUNDS = 2
FACTORY_CONSTRUCTION_ROUNDS = 3
UPGRADE_CONSTRUCTION_ROUNDS = 2  # For hotels, malls and megafactories.
MAX_BUILDINGS_PER_PROPERTY = 4
MORTGAGE_PERCENT = 50  # Of the property's price.
MORTGAGE_INTEREST_PERCENT = 10

HOUSE_COST = 100
HOUSE_RENT = 40  # Except on residential land.
STORE_COST = 120
STORE_INCOME = 20
FACTORY_COST = 200
FACTORY_INCOME = 30
ADMINISTRATIVE_BUILDING_COST = 160

# On top of the four buildings each one replaces.
HOTEL_COST = 300
MALL_COST = 500
MEGAFACTORY_COST = 800

MALL_FEE = 100  # From each rival, every round.
MEGAFACTORY_INCOME = 200

LUXURY_FINISHES_COST = 100
IMPROVED_LOGISTICS_COST = 80
SECURITY_COST_PER_LEVEL = 60

SABOTAGE_FIRST_ROUND = 4
SABOTAGE_COST = 100
DAMAGE_EXTRA_COST = 50  # Damage does more than a disruption.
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
DISRUPTION_ROUNDS = (1, 3)
REPAIR_ROUNDS = 1  # How long damaged buildings stay disrupted.
REPAIR_PERCENT = 50
