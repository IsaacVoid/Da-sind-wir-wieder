from dataclasses import dataclass
from enum import Enum, auto
from random import Random
from typing import NamedTuple

from game import balance
from game.board import Board, Position
from game.buildings import Building
from game.economy import Economy
from game.events import RandomEvent, draw_event
from game.money import change_by_percent
from game.player import Player, Purchase
from game.properties import Perk, Property, TransportTerminal


class IllegalAction(Exception):
    """The rules do not allow this action now."""


class Phase(Enum):
    ROLL = auto()
    MOVE = auto()
    MANAGE = auto()
    GAME_OVER = auto()


class Sabotage(Enum):
    DISRUPTION = "Cut what the buildings on a property earn"
    DAMAGE = "Make the owner pay for repairs"


@dataclass
class SabotageOrder:
    saboteur: Player
    victim: Player
    property: Property
    kind: Sabotage
    turns_left: int  # Counts only turns of players other than the saboteur.


class SabotageReport(NamedTuple):
    """What every player learns about a sabotage."""

    round: int
    victim: Player
    property: Property
    kind: Sabotage
    culprit: Player | None  # None when the saboteur was not caught.


class EventReport(NamedTuple):
    round: int
    event: RandomEvent
    player: Player | None  # Who it affects and may see it. None means everyone.


class Game:
    """Runs turns and rounds. A user interface only needs to talk to this class.

    A turn is: optionally ride, roll, move, any number of
    buy/build/add_perk/sell and up to sabotages_left sabotages, end_turn.
    """

    TAX_INTERVAL = 4
    SABOTAGE_DELAY = (2, 6)
    SABOTAGES_PER_TURN = (1, 3)

    def __init__(self, player_names: list[str], rng: Random, board: Board | None = None) -> None:
        if len(player_names) < 2:
            raise ValueError("The game needs at least two players")
        self.rng = rng
        self.board = board or Board.shuffled(rng)
        self.economy = Economy(self.board)
        self.players = [
            Player(name, balance.STARTING_CREDITS, Board.CENTER) for name in player_names
        ]
        self.round = 1
        self.dice: tuple[int, int] | None = None
        self.sabotage_reports: list[SabotageReport] = []
        self._sabotage_orders: list[SabotageOrder] = []  # Secret until they strike.
        self.event_reports: list[EventReport] = []
        self._rolls_to_global_event = rng.randint(*balance.GLOBAL_EVENT_ROLLS)
        self._start_turn(self.players[0])

    @property
    def winner(self) -> Player | None:
        if self.phase is not Phase.GAME_OVER:
            return None
        return next((p for p in self.players if not p.bankrupt), None)

    def ride_destinations(self) -> set[Position]:
        """Terminals the current player can ride to before rolling."""
        terminals = {
            position
            for position, property_ in self.board.squares.items()
            if isinstance(property_, TransportTerminal)
        }
        start = self.current_player.position
        if self.phase is not Phase.ROLL or self.has_ridden or start not in terminals:
            return set()
        return terminals - {start}

    def ride(self, destination: Position) -> None:
        """Ride between terminals, at most once per turn, and pay the fare."""
        self._require_phase(Phase.ROLL)
        if destination not in self.ride_destinations():
            raise IllegalAction("You cannot ride there")
        player = self.current_player
        terminal = self.board.property_at(destination)
        if terminal.owner not in (None, player):
            fare = self.economy.rent_for(terminal)
            self._spend(fare)
            terminal.owner.credits += fare
        player.position = destination
        self.has_ridden = True

    def roll(self) -> set[Position]:
        """Roll 2D3, which can set off random events, and return the squares in reach."""
        self._require_phase(Phase.ROLL)
        self.dice = (self.rng.randint(1, 3), self.rng.randint(1, 3))
        self.phase = Phase.MOVE
        self._trigger_events()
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
            owner.credits += self._charge(player, self.economy.rent_for(property_))
            if player.bankrupt:
                self._advance()

    def buy(self) -> None:
        """Buy the square the current player stands on."""
        self._require_phase(Phase.MANAGE)
        property_ = self.board.property_at(self.current_player.position)
        if property_.owner is not None:
            raise IllegalAction("That property already has an owner")
        self._spend(property_.price, Purchase.PROPERTY)
        property_.owner = self.current_player

    def build(self, property_: Property, building: type[Building]) -> None:
        self._require_own(property_)
        if not property_.can_build(building):
            raise IllegalAction("That building cannot be built there")
        cost = self.economy.build_cost_for(self.current_player, property_, building)
        self._spend(cost, Purchase.BUILDING)
        property_.buildings.append(building())

    def add_perk(self, property_: Property, perk: Perk) -> None:
        self._require_own(property_)
        if not property_.can_add_perk(perk):
            raise IllegalAction("That perk cannot be added there")
        self._spend(perk.cost, Purchase.PERK)
        property_.perks[perk] += 1

    def sabotage(self, property_: Property, kind: Sabotage) -> None:
        """Pay agents to attack another player's buildings some turns from now.

        A user interface must keep this secret; sabotage_reports holds what is public.
        """
        self._require_phase(Phase.MANAGE)
        if self.round < balance.SABOTAGE_FIRST_ROUND:
            raise IllegalAction(f"Sabotage starts in round {balance.SABOTAGE_FIRST_ROUND}")
        if not self.sabotages_left:
            raise IllegalAction("You have no sabotages left this turn")
        victim = property_.owner
        if victim in (None, self.current_player):
            raise IllegalAction("You can sabotage only another player's property")
        if not property_.buildings:
            raise IllegalAction("There are no buildings to sabotage there")
        self._spend(self.sabotage_cost, Purchase.SABOTAGE)
        self.sabotages_left -= 1
        self.sabotage_cost += balance.SABOTAGE_COST_INCREASE
        delay = self.rng.randint(*self.SABOTAGE_DELAY)
        self._sabotage_orders.append(
            SabotageOrder(self.current_player, victim, property_, kind, delay)
        )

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
        self._strike()
        if self._check_game_over():
            return
        waiting = self.players[self.players.index(self.current_player) + 1 :]
        next_player = next((p for p in waiting if not p.bankrupt), None)
        if next_player is None:
            self._finish_round()
            if self._check_game_over():
                return
            next_player = next(p for p in self.players if not p.bankrupt)
        self._start_turn(next_player)

    def _start_turn(self, player: Player) -> None:
        self.current_player = player
        self.has_ridden = False
        self.sabotages_left = self.rng.randint(*self.SABOTAGES_PER_TURN)
        self.sabotage_cost = balance.SABOTAGE_COST
        self.phase = Phase.ROLL

    def _finish_round(self) -> None:
        active = [p for p in self.players if not p.bankrupt]
        for player in active:
            player.credits += self.economy.income_for(player)
            for property_type in player.boosted_rounds:
                player.boosted_rounds[property_type] = max(
                    0, player.boosted_rounds[property_type] - 1
                )
        for property_ in self.board.squares.values():
            property_.finish_round()
        if self.round % self.TAX_INTERVAL == 0:
            for player in active:
                self._charge(player, self.economy.tax_for(player))
                player.has_higher_tax = False
        self.round += 1

    def _trigger_events(self) -> None:
        if self.rng.randrange(100) < balance.PERSONAL_EVENT_PERCENT:
            self._run_event([self.current_player], self.current_player)
        self._rolls_to_global_event -= 1
        if self._rolls_to_global_event == 0:
            self._rolls_to_global_event = self.rng.randint(*balance.GLOBAL_EVENT_ROLLS)
            self._run_event([p for p in self.players if not p.bankrupt], None)

    def _run_event(self, affected: list[Player], recipient: Player | None) -> None:
        owned = {player: self.board.owned_by(player) for player in affected}
        event = draw_event(self.rng, [p for properties in owned.values() for p in properties])
        self.event_reports.append(EventReport(self.round, event, recipient))
        for player, properties in owned.items():
            # Bad luck alone never knocks a player out, so they pay what they can.
            payment = event.apply(player, properties, self.rng)
            player.credits -= min(payment, player.credits)

    def _strike(self) -> None:
        """Count the turn that ends now and carry out the sabotages that are due."""
        for order in self._sabotage_orders:
            if order.saboteur is not self.current_player:
                order.turns_left -= 1
        due = [order for order in self._sabotage_orders if not order.turns_left]
        self._sabotage_orders = [o for o in self._sabotage_orders if o.turns_left]
        self.rng.shuffle(due)  # The order they were paid in would be a clue.
        for order in due:
            saboteur, victim, property_ = order.saboteur, order.victim, order.property
            if property_.owner is not victim or not property_.buildings:
                continue
            caught = self.rng.randrange(100) < property_.caught_percent
            if order.kind is Sabotage.DISRUPTION:
                property_.disrupt()
            else:
                self._charge(victim, property_.repair_cost)
            if caught:
                self._charge(saboteur, balance.SABOTAGE_FINE)
            self.sabotage_reports.append(
                SabotageReport(
                    self.round, victim, property_, order.kind, saboteur if caught else None
                )
            )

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

    def _spend(self, amount: int, purchase: Purchase | None = None) -> None:
        """Take an optional payment, using a voucher if the player has one for it."""
        player = self.current_player
        has_voucher = purchase is not None and player.vouchers[purchase] > 0
        if has_voucher:
            amount = change_by_percent(amount, -balance.VOUCHER_PERCENT)
        if amount > player.credits:
            raise IllegalAction("Not enough credits")
        player.credits -= amount
        if has_voucher:
            player.vouchers[purchase] -= 1

    def _require_phase(self, phase: Phase) -> None:
        if self.phase is not phase:
            raise IllegalAction(f"This needs phase {phase.name}, not {self.phase.name}")

    def _require_own(self, property_: Property) -> None:
        self._require_phase(Phase.MANAGE)
        if property_.owner is not self.current_player:
            raise IllegalAction("You do not own that property")
