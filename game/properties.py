from __future__ import annotations

from abc import ABC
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

    @property
    def cost(self) -> int:
        if self is Perk.LUXURY_FINISHES:
            return balance.LUXURY_FINISHES_COST
        return balance.IMPROVED_LOGISTICS_COST


class Property(ABC):
    """One square of the board."""

    # Percentage change in the cost of each building. A building that is not
    # listed cannot be built on this type of property.
    build_cost_change: ClassVar[dict[type[Building], int]] = {}
    allowed_perks: ClassVar[frozenset[Perk]] = frozenset({Perk.LUXURY_FINISHES})

    def __init__(self, tier: int) -> None:
        self.tier = tier
        self.owner: Player | None = None
        self.buildings: list[Building] = []
        self.perks: set[Perk] = set()

    @property
    def price(self) -> int:
        return balance.PROPERTY_PRICE[self.tier]

    @property
    def resale_value(self) -> int:
        value = self.price + sum(building.cost for building in self.buildings)
        return value * balance.RESALE_PERCENT // 100

    def can_build(self, building: type[Building]) -> bool:
        return (
            building in self.build_cost_change
            and len(self.buildings) < balance.MAX_BUILDINGS_PER_PROPERTY
        )

    def build_cost(self, building: type[Building]) -> int:
        return change_by_percent(building.cost, self.build_cost_change[building])

    def can_add_perk(self, perk: Perk) -> bool:
        return perk in self.allowed_perks and perk not in self.perks

    def rent(self) -> int:
        """Credits another player pays for landing here."""
        rent = sum(building.rent for building in self.buildings)
        if Perk.LUXURY_FINISHES in self.perks:
            rent = change_by_percent(rent, 25)
        return rent

    def income(self, store_boost_percent: int) -> int:
        """Credits paid to the owner each round."""
        stores = sum(b.income for b in self.buildings if isinstance(b, Store))
        others = sum(b.income for b in self.buildings if not isinstance(b, Store))
        income = (
            balance.PROPERTY_INCOME[self.tier]
            + others
            + change_by_percent(stores, store_boost_percent)
        )
        if Perk.IMPROVED_LOGISTICS in self.perks:
            income = change_by_percent(income, 5)
        return income

    def return_to_bank(self) -> None:
        self.owner = None
        self.buildings.clear()
        self.perks.clear()


class Residential(Property):
    build_cost_change = {
        House: -25,
        Store: 25,
        Factory: 75,
        AdministrativeBuilding: 25,
    }


class Commercial(Property):
    build_cost_change = {
        House: 10,
        Store: -25,
        Factory: 100,
        AdministrativeBuilding: 25,
    }
    allowed_perks = frozenset(Perk)


class Industrial(Property):
    build_cost_change = {
        House: 100,
        Store: 25,
        Factory: -50,
        AdministrativeBuilding: 25,
    }
    allowed_perks = frozenset(Perk)


class Administrative(Property):
    build_cost_change = {
        House: 25,
        Store: 25,
        Factory: 150,
        AdministrativeBuilding: -25,
    }


class TransportTerminal(Property):
    """Its special effect is an open question in Context.md."""

    allowed_perks = frozenset()


class Service(Property):
    """Its special effect is an open question in Context.md."""

    allowed_perks = frozenset()
