from game import balance
from game.board import Board
from game.buildings import AdministrativeBuilding, Factory
from game.money import change_by_percent
from game.player import Player


class Economy:
    """Calculates amounts that depend on more than one property."""

    ADMINISTRATIVE_TAX_CHANGE = -10

    def __init__(self, board: Board) -> None:
        self.board = board

    def income_for(self, player: Player) -> int:
        properties = self.board.owned_by(player)
        boost = self.store_boost_percent(self._count(Factory, properties))
        return sum(p.income(boost) for p in properties)

    def tax_for(self, player: Player) -> int:
        properties = self.board.owned_by(player)
        tax = balance.TAX_PER_PROPERTY * len(properties)
        for _ in range(self._count(AdministrativeBuilding, properties)):
            tax = change_by_percent(tax, self.ADMINISTRATIVE_TAX_CHANGE)
        return tax

    @staticmethod
    def store_boost_percent(factories: int) -> int:
        """Factories 1-4 add 10% each, 5-8 add 8%, 9-12 add 6%, down to 0%."""
        return sum(max(0, 10 - 2 * (index // 4)) for index in range(factories))

    @staticmethod
    def _count(building_type, properties) -> int:
        return sum(isinstance(b, building_type) for p in properties for b in p.buildings)
