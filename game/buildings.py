from abc import ABC
from typing import ClassVar

from game import balance


class Building(ABC):
    """Something built on a property. Subclasses state what it costs and yields."""

    cost: ClassVar[int]
    rent: ClassVar[int] = 0
    income: ClassVar[int] = 0


class House(Building):
    cost = balance.HOUSE_COST
    rent = balance.HOUSE_RENT


class Store(Building):
    cost = balance.STORE_COST
    income = balance.STORE_INCOME


class Factory(Building):
    """Also boosts the owner's stores; see Economy.store_boost_percent."""

    cost = balance.FACTORY_COST
    income = balance.FACTORY_INCOME


class AdministrativeBuilding(Building):
    """Lowers its owner's property tax; see Economy.tax_for."""

    cost = balance.ADMINISTRATIVE_BUILDING_COST
