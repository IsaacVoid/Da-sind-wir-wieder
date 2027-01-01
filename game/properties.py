from __future__ import annotations

from abc import ABC
from collections import Counter
from enum import Enum
from typing import TYPE_CHECKING, ClassVar

from game import balance
from game.buildings import AdministrativeBuilding, Building, Factory, House, Store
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
    SECURITY_PROTECTION = (0, 50, 70, 90)
    # What the bank pays for a building when it covers its owner's debt.
    DEBT_SALE_PERCENT = 80

    prices: ClassVar[dict[int, int]]  # Indexed by tier.
    # Percentage change in the cost of each building. A building that is not
    # listed cannot be built on this type of property.
    build_cost_change: ClassVar[dict[type[Building], int]] = {}
    allowed_perks: ClassVar[frozenset[Perk]] = frozenset({Perk.LUXURY_FINISHES, Perk.SECURITY})
    # A mortgaged property keeps its owner but does nothing until it is redeemed.
    # The default also covers games saved before mortgages existed.
    mortgaged = False

    def __init__(self, tier: int) -> None:
        self.tier = tier
        self.owner: Player | None = None
        self.buildings: list[Building] = []
        self.perks: Counter[Perk] = Counter()  # Level of each perk.
        self.disruption_percent = 0
        self.disrupted_rounds = 0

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
        return (
            not self.mortgaged
            and building in self.build_cost_change
            and len(self.buildings) < balance.MAX_BUILDINGS_PER_PROPERTY
        )

    def build_cost(self, building: type[Building]) -> int:
        """Cost on this type of land, before the owner's service discount."""
        return change_by_percent(building.cost, self.build_cost_change[building])

    def can_add_perk(self, perk: Perk) -> bool:
        return (
            not self.mortgaged
            and perk in self.allowed_perks
            and self.perks[perk] < perk.max_level
        )

    def rent(self) -> int:
        """Rent from the houses here. Terminals charge a fare; see Economy.rent_for."""
        rent = sum(building.rent for building in self.buildings)
        if Perk.LUXURY_FINISHES in self.perks:
            rent = change_by_percent(rent, 25)
        return change_by_percent(rent, -self.disruption_percent)

    def income(self, store_boost_percent: int) -> int:
        """Credits paid to the owner each round."""
        if self.mortgaged:
            return 0
        stores = sum(b.income for b in self.buildings if isinstance(b, Store))
        others = sum(b.income for b in self.buildings if not isinstance(b, Store))
        from_buildings = others + change_by_percent(stores, store_boost_percent)
        income = balance.PROPERTY_INCOME[self.tier] + change_by_percent(
            from_buildings, -self.disruption_percent
        )
        if Perk.IMPROVED_LOGISTICS in self.perks:
            income = change_by_percent(income, 5)
        return income

    @property
    def repair_cost(self) -> int:
        """Credits the owner pays when saboteurs damage the buildings here."""
        cost = self.buildings_value * balance.REPAIR_PERCENT // 100
        return change_by_percent(cost, -self._protection)

    def disrupt(self) -> None:
        """Cut what the buildings here earn for the next rounds."""
        self.disruption_percent = 100 - self._protection
        self.disrupted_rounds = balance.DISRUPTION_ROUNDS

    def finish_round(self) -> None:
        if self.disrupted_rounds:
            self.disrupted_rounds -= 1
            if not self.disrupted_rounds:
                self.disruption_percent = 0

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
            self.disruption_percent = 0
            self.disrupted_rounds = 0

    def return_to_bank(self) -> None:
        self.owner = None
        self.mortgaged = False
        self.buildings.clear()
        self.perks.clear()
        self.disruption_percent = 0
        self.disrupted_rounds = 0


class Residential(Property):
    prices = {1: 100, 2: 160, 3: 220}
    build_cost_change = {
        House: -25,
        Store: 25,
        Factory: 75,
        AdministrativeBuilding: 25,
    }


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
