from __future__ import annotations

from abc import ABC
from typing import ClassVar

from game import balance


class Building(ABC):
    """Something built on a property. Subclasses state what it costs and yields."""

    cost: ClassVar[int]
    rent: ClassVar[int] = 0
    income: ClassVar[int] = 0
    fee: ClassVar[int] = 0  # What each rival pays its owner every round.
    construction_rounds: ClassVar[int] = balance.CONSTRUCTION_ROUNDS
    # The building it is made from, and how many of those it replaces and counts as.
    made_from: ClassVar[type[Building] | None] = None
    size: ClassVar[int] = 1
    # Until this reaches 0 the building has no effect, and the buildings it replaces keep
    # part of theirs. The default also covers games saved before construction took time.
    rounds_left = 0


class House(Building):
    """Residential land sets its own rent for houses; see Residential."""

    cost = balance.HOUSE_COST
    rent = balance.HOUSE_RENT


class Store(Building):
    cost = balance.STORE_COST
    income = balance.STORE_INCOME


class Factory(Building):
    """Also boosts the owner's stores; see Economy.store_boost_percent."""

    cost = balance.FACTORY_COST
    income = balance.FACTORY_INCOME
    construction_rounds = balance.FACTORY_CONSTRUCTION_ROUNDS


class AdministrativeBuilding(Building):
    """Lowers its owner's property tax; see Economy.tax_for."""

    cost = balance.ADMINISTRATIVE_BUILDING_COST
    construction_rounds = balance.ADMINISTRATIVE_BUILDING_CONSTRUCTION_ROUNDS


class Hotel(House):
    """Its rent depends on the tier of the land; see Property.HOTEL_RENTS."""

    made_from = House
    size = 4
    cost = balance.HOTEL_COST
    construction_rounds = balance.UPGRADE_CONSTRUCTION_ROUNDS


class Mall(Store):
    made_from = Store
    size = 4
    cost = balance.MALL_COST
    construction_rounds = balance.UPGRADE_CONSTRUCTION_ROUNDS
    income = Store.income * size
    fee = balance.MALL_FEE


class Megafactory(Factory):
    made_from = Factory
    size = 4
    cost = balance.MEGAFACTORY_COST
    construction_rounds = balance.UPGRADE_CONSTRUCTION_ROUNDS
    income = balance.MEGAFACTORY_INCOME
