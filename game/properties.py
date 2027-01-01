from __future__ import annotations

from abc import ABC
from collections import Counter
from enum import Enum
from itertools import zip_longest
from typing import TYPE_CHECKING, ClassVar

from game import balance
from game.buildings import AdministrativeBuilding, Building, Factory, Hotel, House, Store
from game.money import change_by_percent

if TYPE_CHECKING:
    from game.player import Player


class Perk(Enum):
    LUXURY_FINISHES = "Luxury finishes"
    IMPROVED_LOGISTICS = "Improved logistics"
    SECURITY = "Security"

    @property
    def cost(self) -> int:
        """Cost of one level."""
        return {
            Perk.LUXURY_FINISHES: balance.LUXURY_FINISHES_COST,
            Perk.IMPROVED_LOGISTICS: balance.IMPROVED_LOGISTICS_COST,
            Perk.SECURITY: balance.SECURITY_COST_PER_LEVEL,
        }[self]

    @property
    def max_level(self) -> int:
        return 3 if self is Perk.SECURITY else 1


class Property(ABC):
    """One square of the board."""

    # Percentage of a sabotage that each level of security stops.
    SECURITY_PROTECTION = (0, 20, 40, 60)
    # What the bank pays for a building when it covers its owner's debt.
    DEBT_SALE_PERCENT = 80
    # Rent of a property with a hotel, land included. Indexed by tier.
    HOTEL_RENTS = {1: 1000, 2: 1500, 3: 2000}
    # What four buildings still do while a bigger one takes their place.
    UPGRADE_PERCENT = 75

    prices: ClassVar[dict[int, int]]  # Indexed by tier.
    # Percentage change in the cost of each building. A building that is not
    # listed cannot be built on this type of property.
    build_cost_change: ClassVar[dict[type[Building], int]] = {}
    allowed_perks: ClassVar[frozenset[Perk]] = frozenset({Perk.LUXURY_FINISHES, Perk.SECURITY})
    # A mortgaged property keeps its owner but does nothing until it is redeemed.
    # The default also covers games saved before mortgages existed.
    mortgaged = False
    # Percentage cut from what the buildings earn in this round and each one after it.
    # The defaults also cover games saved before sabotages faded.
    disruption: tuple[int, ...] = ()
    disrupted_turns = 0  # Turns until the next of those rounds.

    def __init__(self, tier: int) -> None:
        self.tier = tier
        self.owner: Player | None = None
        self.buildings: list[Building] = []
        self.perks: Counter[Perk] = Counter()  # Level of each perk.
        self.disruption = ()

    @property
    def price(self) -> int:
        return self.prices[self.tier]

    @property
    def value(self) -> int:
        """Price of the land plus its buildings. Perks add nothing."""
        return self.price + self.buildings_value

    @property
    def resale_value(self) -> int:
        return self.value * balance.RESALE_PERCENT // 100

    @property
    def buildings_value(self) -> int:
        """What the buildings here cost on this type of land, before discounts."""
        return sum(self.build_cost(type(b)) for b in self.buildings)

    @property
    def finished_buildings(self) -> list[Building]:
        return [b for b in self.buildings if not b.rounds_left]

    @property
    def _upgrade(self) -> Building | None:
        """The bigger building under construction here. It is the only one on the property."""
        return next((b for b in self.buildings if b.made_from and b.rounds_left), None)

    @property
    def _working_buildings(self) -> list[Building]:
        """The finished buildings, or the four that an upgrade is replacing."""
        if self._upgrade:
            return [self._upgrade.made_from() for _ in range(self._upgrade.size)]
        return self.finished_buildings

    def _while_upgrading(self, amount: int) -> int:
        return amount * self.UPGRADE_PERCENT // 100 if self._upgrade else amount

    def count_working(self, building_type: type[Building]) -> int:
        """Buildings of this type that have an effect. A bigger one counts as four."""
        return self._while_upgrading(
            sum(b.size for b in self._working_buildings if isinstance(b, building_type))
        )

    @property
    def mortgage_value(self) -> int:
        return self.price * balance.MORTGAGE_PERCENT // 100

    @property
    def redeem_cost(self) -> int:
        return change_by_percent(self.mortgage_value, balance.MORTGAGE_INTEREST_PERCENT)

    def debt_sale_value(self, building: Building) -> int:
        return self.build_cost(type(building)) * self.DEBT_SALE_PERCENT // 100

    @property
    def collateral(self) -> int:
        """What the bank would pay to cover a debt with everything here."""
        if self.mortgaged:
            return 0
        return self.mortgage_value + sum(self.debt_sale_value(b) for b in self.buildings)

    def can_build(self, building: type[Building]) -> bool:
        if self.mortgaged:
            return False
        if building.made_from:
            ready = [b for b in self.finished_buildings if type(b) is building.made_from]
            return len(ready) == building.size
        return (
            building in self.build_cost_change
            and sum(b.size for b in self.buildings) < balance.MAX_BUILDINGS_PER_PROPERTY
        )

    def build_cost(self, building: type[Building]) -> int:
        """Cost on this type of land, before the owner's service discount.

        For a building made from others, this includes what those cost.
        """
        if building.made_from:
            return building.cost + building.size * self.build_cost(building.made_from)
        return change_by_percent(building.cost, self.build_cost_change[building])

    def can_add_perk(self, perk: Perk) -> bool:
        return (
            not self.mortgaged
            and perk in self.allowed_perks
            and self.perks[perk] < perk.max_level
        )

    def rent(self) -> int:
        """Rent for the land and its houses. Terminals charge a fare; see Economy.rent_for."""
        return self._rent_with(self._after_cuts(self._buildings_rent(self._working_buildings)))

    def rent_once_built(self, building: type[Building]) -> int:
        """Rent when this building, and any others under construction here, are finished."""
        others = [] if building.made_from else self.buildings
        return self._rent_with(self._buildings_rent([*others, building()]))

    @property
    def base_rent(self) -> int:
        """Rent for the land alone."""
        return self.price * balance.LAND_RENT_PERCENT // 100

    def _buildings_rent(self, buildings: list[Building]) -> int:
        """What these buildings add to the base rent."""
        if any(isinstance(b, Hotel) for b in buildings):
            return self.HOTEL_RENTS[self.tier] - self.base_rent
        return self._houses_rent(sum(isinstance(b, House) for b in buildings))

    def _houses_rent(self, houses: int) -> int:
        return House.rent * houses

    def _after_cuts(self, amount: int) -> int:
        """What is left of the buildings' rent or income during an upgrade or a disruption."""
        return change_by_percent(self._while_upgrading(amount), -self.disruption_percent)

    def _rent_with(self, from_buildings: int) -> int:
        rent = self.base_rent + from_buildings
        if Perk.LUXURY_FINISHES in self.perks:
            rent = change_by_percent(rent, 25)
        return rent

    def income(self, store_boost_percent: int) -> int:
        """Credits paid to the owner each round."""
        if self.mortgaged:
            return 0
        buildings = self._working_buildings
        stores = sum(b.income for b in buildings if isinstance(b, Store))
        others = sum(b.income for b in buildings if not isinstance(b, Store))
        from_buildings = others + change_by_percent(stores, store_boost_percent)
        income = balance.PROPERTY_INCOME[self.tier] + self._after_cuts(from_buildings)
        if Perk.IMPROVED_LOGISTICS in self.perks:
            income = change_by_percent(income, 5)
        return income

    def fee(self, store_boost_percent: int) -> int:
        """Credits each rival pays the owner every round. Only finished malls charge it."""
        fee = sum(b.fee for b in self.finished_buildings)
        return self._after_cuts(change_by_percent(fee, store_boost_percent))

    @property
    def repair_cost(self) -> int:
        """Credits the owner pays when saboteurs damage the buildings here."""
        cost = self.buildings_value * balance.REPAIR_PERCENT // 100
        return change_by_percent(cost, -self._protection)

    @property
    def disruption_percent(self) -> int:
        return self.disruption[0] if self.disruption else 0

    @property
    def disrupted_rounds(self) -> int:
        return len(self.disruption)

    def disrupt(self, rounds: int, players: int) -> None:
        """Cut what the buildings here earn, by less each round.

        A round lasts one turn of each player, counted from now. If the property is already
        disrupted, the stronger cut counts in each round.
        """
        new = (
            100 * left // rounds * (100 - self._protection) // 100
            for left in range(rounds, 0, -1)
        )
        self.disruption = tuple(
            max(cuts) for cuts in zip_longest(self.disruption, new, fillvalue=0)
        )
        self.disrupted_turns = players

    def finish_turn(self, players: int) -> None:
        if self.disruption:
            self.disrupted_turns -= 1
            if not self.disrupted_turns:
                self.disruption = self.disruption[1:]
                self.disrupted_turns = players

    @property
    def _protection(self) -> int:
        return self.SECURITY_PROTECTION[self.perks[Perk.SECURITY]]

    @property
    def caught_percent(self) -> int:
        """Chance that saboteurs who strike here are caught."""
        return balance.CAUGHT_PERCENT[self.perks[Perk.SECURITY]]

    def remove_building(self, building: Building) -> None:
        self.buildings.remove(building)
        if not self.buildings:  # Nothing is left to disrupt.
            self.disruption = ()

    def return_to_bank(self) -> None:
        self.owner = None
        self.mortgaged = False
        self.buildings.clear()
        self.perks.clear()
        self.disruption = ()


class Residential(Property):
    prices = {1: 100, 2: 160, 3: 220}
    BASE_RENTS = {1: 40, 2: 60, 3: 80}  # Indexed by tier.
    # Percentage of the base rent that is added to it. Indexed by the number of houses.
    HOUSES_RENT_PERCENT = (0, 150, 400, 700, 1100)
    build_cost_change = {
        House: -25,
        Store: 25,
        Factory: 75,
        AdministrativeBuilding: 25,
    }

    @property
    def base_rent(self) -> int:
        return self.BASE_RENTS[self.tier]

    def _houses_rent(self, houses: int) -> int:
        return self.base_rent * self.HOUSES_RENT_PERCENT[houses] // 100


class Commercial(Property):
    prices = {1: 180, 2: 260, 3: 340}
    build_cost_change = {
        House: 10,
        Store: -25,
        Factory: 100,
        AdministrativeBuilding: 25,
    }
    allowed_perks = frozenset(Perk)


class Industrial(Property):
    prices = {1: 220, 2: 310, 3: 400}
    build_cost_change = {
        House: 100,
        Store: 25,
        Factory: -50,
        AdministrativeBuilding: 25,
    }
    allowed_perks = frozenset(Perk)


class Administrative(Property):
    prices = {1: 100, 2: 160, 3: 220}
    build_cost_change = {
        House: 25,
        Store: 25,
        Factory: 150,
        AdministrativeBuilding: -25,
    }


class TransportTerminal(Property):
    """Links to every other terminal; see Game.ride and Economy.rent_for."""

    prices = {1: 140, 2: 200, 3: 260}
    allowed_perks = frozenset()


class Service(Property):
    """Lowers its owner's building costs; see Economy.build_cost_for."""

    prices = {1: 140, 2: 200, 3: 260}
    allowed_perks = frozenset()
