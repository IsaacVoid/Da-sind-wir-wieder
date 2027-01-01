from game import balance
from game.board import Board
from game.buildings import AdministrativeBuilding, Building, Factory
from game.money import change_by_percent
from game.player import Player
from game.properties import Property, Service, TransportTerminal


class Economy:
    """Calculates amounts that depend on more than one property."""

    ADMINISTRATIVE_TAX_CHANGE = -10
    SERVICE_BUILD_COST_CHANGE = -5
    TERMINAL_FARE = 20

    def __init__(self, board: Board) -> None:
        self.board = board

    def rent_for(self, property_: Property) -> int:
        """Credits another player pays the owner for arriving at an owned property."""
        if property_.mortgaged:
            return 0
        if isinstance(property_, TransportTerminal):
            return self.TERMINAL_FARE * self._count_owned(TransportTerminal, property_.owner)
        return property_.rent()

    def build_cost_for(
        self, player: Player, property_: Property, building: type[Building]
    ) -> int:
        discount = self.SERVICE_BUILD_COST_CHANGE * self._count_owned(Service, player)
        # The buildings that a bigger one replaces are already paid for.
        cost = building.cost if building.made_from else property_.build_cost(building)
        return change_by_percent(cost, discount)

    def income_for(self, player: Player) -> int:
        properties = self.board.owned_by(player)
        boost = self.store_boost_percent(self._count(Factory, properties))
        income = balance.ROUND_INCOME
        for property_ in properties:
            event_boost = (
                balance.EVENT_BOOST_PERCENT if player.boosted_rounds[type(property_)] else 0
            )
            income += change_by_percent(property_.income(boost), event_boost)
        return income

    def mall_fee_for(self, owner: Player) -> int:
        """Credits each rival pays this player every round for all their malls."""
        properties = self.board.owned_by(owner)
        boost = self.store_boost_percent(self._count(Factory, properties))
        return sum(p.fee(boost) for p in properties)

    def tax_for(self, player: Player) -> int:
        properties = self.board.owned_by(player)
        tax = sum(p.value for p in properties if not p.mortgaged) * balance.TAX_PERCENT // 100
        for _ in range(self._count(AdministrativeBuilding, properties)):
            tax = change_by_percent(tax, self.ADMINISTRATIVE_TAX_CHANGE)
        if player.has_higher_tax:
            tax = change_by_percent(tax, balance.EVENT_TAX_PERCENT)
        return tax

    def collateral_for(self, player: Player) -> int:
        """The most the bank would pay to cover the player's debts."""
        return sum(p.collateral for p in self.board.owned_by(player))

    @staticmethod
    def store_boost_percent(factories: int) -> int:
        """Factories 1-4 add 10% each, 5-8 add 8%, 9-12 add 6%, down to 0%."""
        return sum(max(0, 10 - 2 * (index // 4)) for index in range(factories))

    def _count_owned(self, property_type: type[Property], player: Player) -> int:
        return sum(
            isinstance(p, property_type) and not p.mortgaged
            for p in self.board.owned_by(player)
        )

    @staticmethod
    def _count(building_type, properties) -> int:
        return sum(p.count_working(building_type) for p in properties)
