from enum import Enum, auto
from random import Random

from game import balance
from game.board import Board, Position
from game.buildings import Building
from game.economy import Economy
from game.player import Player
from game.properties import Perk, Property


class IllegalAction(Exception):
    """The rules do not allow this action now."""


class Phase(Enum):
    ROLL = auto()
    MOVE = auto()
    MANAGE = auto()
    GAME_OVER = auto()


class Game:
    """Runs turns and rounds. A user interface only needs to talk to this class.

    A turn is: roll, move, any number of buy/build/add_perk/sell, end_turn.
    """

    TAX_INTERVAL = 4

    def __init__(self, player_names: list[str], rng: Random, board: Board | None = None) -> None:
        if len(player_names) < 2:
            raise ValueError("The game needs at least two players")
        self.rng = rng
        self.board = board or Board.shuffled(rng)
        self.economy = Economy(self.board)
        self.players = [
            Player(name, balance.STARTING_CREDITS, Board.CENTER) for name in player_names
        ]
        self.current_player = self.players[0]
        self.round = 1
        self.phase = Phase.ROLL
        self.dice: tuple[int, int] | None = None

    @property
    def winner(self) -> Player | None:
        if self.phase is not Phase.GAME_OVER:
            return None
        return next((p for p in self.players if not p.bankrupt), None)

    def roll(self) -> set[Position]:
        """Roll 2D3 and return the squares the player can choose from."""
        self._require_phase(Phase.ROLL)
        self.dice = (self.rng.randint(1, 3), self.rng.randint(1, 3))
        self.phase = Phase.MOVE
        return self.board.destinations(self.current_player.position, self.dice)

    def move(self, destination: Position) -> None:
        """Move and pay rent if another player owns the square."""
        self._require_phase(Phase.MOVE)
        player = self.current_player
        if destination not in self.board.destinations(player.position, self.dice):
            raise IllegalAction("The dice do not reach that square")
        player.position = destination
        self.phase = Phase.MANAGE

        property_ = self.board.property_at(destination)
        if property_.owner not in (None, player):
            owner = property_.owner
            owner.credits += self._charge(player, property_.rent())
            if player.bankrupt:
                self._advance()

    def buy(self) -> None:
        """Buy the square the current player stands on."""
        self._require_phase(Phase.MANAGE)
        property_ = self.board.property_at(self.current_player.position)
        if property_.owner is not None:
            raise IllegalAction("That property already has an owner")
        self._spend(property_.price)
        property_.owner = self.current_player

    def build(self, property_: Property, building: type[Building]) -> None:
        self._require_own(property_)
        if not property_.can_build(building):
            raise IllegalAction("That building cannot be built there")
        self._spend(property_.build_cost(building))
        property_.buildings.append(building())

    def add_perk(self, property_: Property, perk: Perk) -> None:
        self._require_own(property_)
        if not property_.can_add_perk(perk):
            raise IllegalAction("That perk cannot be added there")
        self._spend(perk.cost)
        property_.perks.add(perk)

    def sell(self, property_: Property) -> None:
        """Sell a property, with everything on it, to the bank."""
        self._require_own(property_)
        self.current_player.credits += property_.resale_value
        property_.return_to_bank()

    def end_turn(self) -> None:
        self._require_phase(Phase.MANAGE)
        self._advance()

    def _advance(self) -> None:
        if self._check_game_over():
            return
        waiting = self.players[self.players.index(self.current_player) + 1 :]
        next_player = next((p for p in waiting if not p.bankrupt), None)
        if next_player is None:
            self._finish_round()
            if self._check_game_over():
                return
            next_player = next(p for p in self.players if not p.bankrupt)
        self.current_player = next_player
        self.phase = Phase.ROLL

    def _finish_round(self) -> None:
        active = [p for p in self.players if not p.bankrupt]
        for player in active:
            player.credits += self.economy.income_for(player)
        if self.round % self.TAX_INTERVAL == 0:
            for player in active:
                self._charge(player, self.economy.tax_for(player))
        self.round += 1

    def _check_game_over(self) -> bool:
        if sum(not p.bankrupt for p in self.players) <= 1:
            self.phase = Phase.GAME_OVER
            return True
        return False

    def _charge(self, player: Player, amount: int) -> int:
        """Collect a mandatory payment and return what the player could pay."""
        paid = min(amount, player.credits)
        player.credits -= paid
        if paid < amount:
            player.bankrupt = True
            for property_ in self.board.owned_by(player):
                property_.return_to_bank()
        return paid

    def _spend(self, amount: int) -> None:
        if amount > self.current_player.credits:
            raise IllegalAction("Not enough credits")
        self.current_player.credits -= amount

    def _require_phase(self, phase: Phase) -> None:
        if self.phase is not phase:
            raise IllegalAction(f"This needs phase {phase.name}, not {self.phase.name}")

    def _require_own(self, property_: Property) -> None:
        self._require_phase(Phase.MANAGE)
        if property_.owner is not self.current_player:
            raise IllegalAction("You do not own that property")
