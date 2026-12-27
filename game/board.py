from __future__ import annotations

from random import Random
from typing import TYPE_CHECKING, NamedTuple

from game import balance
from game.properties import (
    Administrative,
    Commercial,
    Industrial,
    Property,
    Residential,
    Service,
    TransportTerminal,
)

if TYPE_CHECKING:
    from game.player import Player


class Position(NamedTuple):
    x: int
    y: int


class Board:
    """The 7x7 grid. It knows where things are, not what they cost."""

    SIZE = 7
    CENTER = Position(3, 3)
    PROPERTY_COUNTS: dict[type[Property], int] = {
        Residential: 19,
        Commercial: 8,
        Industrial: 8,
        Administrative: 6,
        TransportTerminal: 4,
        Service: 4,
    }

    def __init__(self, squares: dict[Position, Property]) -> None:
        self.squares = squares

    @classmethod
    def shuffled(cls, rng: Random) -> Board:
        types = [t for t, count in cls.PROPERTY_COUNTS.items() for _ in range(count)]
        rng.shuffle(types)
        tiers = list(balance.PROPERTY_INCOME)
        positions = [Position(x, y) for y in range(cls.SIZE) for x in range(cls.SIZE)]
        return cls(
            {
                position: property_type(rng.choice(tiers))
                for position, property_type in zip(positions, types, strict=True)
            }
        )

    def property_at(self, position: Position) -> Property:
        return self.squares[position]

    def owned_by(self, player: Player) -> list[Property]:
        return [p for p in self.squares.values() if p.owner is player]

    def destinations(self, start: Position, dice: tuple[int, int]) -> set[Position]:
        """Squares reachable with one die per axis, or both dice in one direction."""
        first, second = dice
        steps = [(first, second), (second, first)]
        steps += [(first + second, 0), (0, first + second)]
        candidates = {
            Position(start.x + dx * x_sign, start.y + dy * y_sign)
            for dx, dy in steps
            for x_sign in (1, -1)
            for y_sign in (1, -1)
        }
        return candidates & self.squares.keys()
