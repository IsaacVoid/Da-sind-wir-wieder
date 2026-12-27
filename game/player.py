from collections import Counter
from enum import Enum

from game.board import Position
from game.properties import Property


class Purchase(Enum):
    """What a voucher can be used on."""

    PROPERTY = "property"
    BUILDING = "building"
    PERK = "perk"
    SABOTAGE = "sabotage"


class Player:
    def __init__(self, name: str, credits: int, position: Position) -> None:
        self.name = name
        self.credits = credits
        self.position = position
        self.bankrupt = False
        self.vouchers: Counter[Purchase] = Counter()
        self.boosted_rounds: Counter[type[Property]] = Counter()  # Rounds left per type.
        self.has_higher_tax = False
