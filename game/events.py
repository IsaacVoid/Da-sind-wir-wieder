from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
from random import Random
from typing import ClassVar

from game import balance
from game.player import Player, Purchase
from game.properties import Property


class RandomEvent(ABC):
    """Something that happens to one player, or to all of them at once."""

    weight: ClassVar[int]  # How often it is drawn compared with the others.

    @classmethod
    def can_happen(cls, properties: list[Property]) -> bool:
        """Whether it would change anything for the owners of these properties."""
        return True

    @classmethod
    @abstractmethod
    def draw(cls, rng: Random, properties: list[Property]) -> RandomEvent:
        """Pick the details of the event."""

    @property
    @abstractmethod
    def description(self) -> str: ...

    @abstractmethod
    def apply(self, player: Player, properties: list[Property], rng: Random) -> int:
        """Change the player and return the credits they owe the bank."""


class Voucher(RandomEvent):
    weight = 25

    def __init__(self, purchase: Purchase) -> None:
        self.purchase = purchase

    @classmethod
    def draw(cls, rng: Random, properties: list[Property]) -> Voucher:
        return cls(rng.choice(list(Purchase)))

    @property
    def description(self) -> str:
        return f"{balance.VOUCHER_PERCENT}% off your next {self.purchase.value}"

    def apply(self, player: Player, properties: list[Property], rng: Random) -> int:
        player.vouchers[self.purchase] += 1
        return 0


class IncomeBoost(RandomEvent):
    weight = 20

    def __init__(self, property_type: type[Property]) -> None:
        self.property_type = property_type

    @classmethod
    def can_happen(cls, properties: list[Property]) -> bool:
        return bool(properties)

    @classmethod
    def draw(cls, rng: Random, properties: list[Property]) -> IncomeBoost:
        return cls(type(rng.choice(properties)))

    @property
    def description(self) -> str:
        return (
            f"{self.property_type.__name__} properties earn {balance.EVENT_BOOST_PERCENT}% "
            f"more for {balance.EVENT_BOOST_ROUNDS} rounds"
        )

    def apply(self, player: Player, properties: list[Property], rng: Random) -> int:
        player.boosted_rounds[self.property_type] = balance.EVENT_BOOST_ROUNDS
        return 0


class BonusMoney(RandomEvent):
    weight = 15

    @classmethod
    def draw(cls, rng: Random, properties: list[Property]) -> BonusMoney:
        return cls()

    @property
    def description(self) -> str:
        return f"The bank pays you {balance.EVENT_BONUS} credits"

    def apply(self, player: Player, properties: list[Property], rng: Random) -> int:
        player.credits += balance.EVENT_BONUS
        return 0


class HigherTax(RandomEvent):
    weight = 20

    @classmethod
    def can_happen(cls, properties: list[Property]) -> bool:
        return bool(properties)

    @classmethod
    def draw(cls, rng: Random, properties: list[Property]) -> HigherTax:
        return cls()

    @property
    def description(self) -> str:
        return f"Your next tax is {balance.EVENT_TAX_PERCENT}% higher"

    def apply(self, player: Player, properties: list[Property], rng: Random) -> int:
        player.has_higher_tax = True
        return 0


class RepairScope(Enum):
    ONE = "one of your properties"
    SEVERAL = "several of your properties"
    ALL = "all your properties"


class Repairs(RandomEvent):
    weight = 20
    SCOPE_WEIGHTS = {RepairScope.ONE: 70, RepairScope.SEVERAL: 25, RepairScope.ALL: 5}

    def __init__(self, scope: RepairScope) -> None:
        self.scope = scope

    @classmethod
    def can_happen(cls, properties: list[Property]) -> bool:
        return any(p.buildings for p in properties)

    @classmethod
    def draw(cls, rng: Random, properties: list[Property]) -> Repairs:
        scopes = cls.SCOPE_WEIGHTS
        return cls(rng.choices(list(scopes), list(scopes.values()))[0])

    @property
    def description(self) -> str:
        return f"The buildings on {self.scope.value} need repairs"

    def apply(self, player: Player, properties: list[Property], rng: Random) -> int:
        built = [p for p in properties if p.buildings]
        if self.scope is not RepairScope.ALL:
            count = 1 if self.scope is RepairScope.ONE else rng.randint(2, 3)
            built = rng.sample(built, min(count, len(built)))
        return sum(p.buildings_value * balance.EVENT_REPAIR_PERCENT // 100 for p in built)


EVENT_TYPES: list[type[RandomEvent]] = [
    Voucher,
    IncomeBoost,
    BonusMoney,
    HigherTax,
    Repairs,
]


def draw_event(rng: Random, properties: list[Property]) -> RandomEvent:
    """Draw an event for the owners of these properties."""
    possible = [event for event in EVENT_TYPES if event.can_happen(properties)]
    event_type = rng.choices(possible, [event.weight for event in possible])[0]
    return event_type.draw(rng, properties)
