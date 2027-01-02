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
    # Saved games store these by their text, so it must not change.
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
    # The defaults cover games saved before reports had these.
    rounds: int | None = None  # How long the buildings earn less.
    repairs: int | None = None  # For the victim only, because it gives their security away.


class EventReport(NamedTuple):
    round: int
    event: RandomEvent
    player: Player | None  # Who it affects. None means everyone.

    @property
    def secret(self) -> bool:
        """Whether only the affected player may know about it."""
        return self.player is not None and not self.event.public

    def visible_to(self, viewer: Player) -> bool:
        return not self.secret or self.player is viewer


class Action(Enum):
    RIDE = auto()
    MOVE = auto()
    RENT = auto()
    BUY = auto()
    BUILD = auto()
    PERK = auto()
    SELL = auto()
    INCOME = auto()
    TAX = auto()
    OUT = auto()
    LEAVE = auto()
    # Saved games store these by number, so new ones go at the end.
    DEBT = auto()
    DEBT_SALE = auto()
    MORTGAGE = auto()
    REDEEM = auto()
    MALL_FEE = auto()


class LogEntry(NamedTuple):
    """Something every player can see happen."""

    round: int
    action: Action
    player: Player | None = None  # None when it happens to everyone.
    property: Property | None = None
    amount: int | None = None
    detail: str | None = None


class Game:
    """Runs turns and rounds. A user interface only needs to talk to this class.

    A turn is: optionally ride, roll, move, optionally buy, end_turn. Any number of
    build/add_perk/sell/redeem and up to sabotages_left sabotages fit in after the roll,
    before or after the move.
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
        self.log: list[LogEntry | SabotageReport | EventReport] = []
        self._sabotage_orders: list[SabotageOrder] = []  # Secret until they strike.
        self._rolls_to_global_event = rng.randint(*balance.GLOBAL_EVENT_ROLLS)
        self._start_turn(self.players[0])

    @property
    def winner(self) -> Player | None:
        if self.phase is not Phase.GAME_OVER:
            return None
        return next((p for p in self.players if not p.bankrupt), None)

    @property
    def tax_round(self) -> int:
        """The round that ends with the next tax."""
        return -(-self.round // self.TAX_INTERVAL) * self.TAX_INTERVAL

    @property
    def sabotage_reports(self) -> list[SabotageReport]:
        return [entry for entry in self.log if isinstance(entry, SabotageReport)]

    @property
    def event_reports(self) -> list[EventReport]:
        return [entry for entry in self.log if isinstance(entry, EventReport)]

    def price_for(self, player: Player, amount: int, purchase: Purchase) -> int:
        """What the player pays for something, using a voucher if they have one."""
        if player.vouchers[purchase]:
            return change_by_percent(amount, -balance.VOUCHER_PERCENT)
        return amount

    def leave(self, player: Player) -> None:
        """Give up. The player's properties return to the bank."""
        if self.phase is Phase.GAME_OVER or player.bankrupt:
            raise IllegalAction("You are not playing")
        self._remove(player, Action.LEAVE)
        if player is self.current_player:
            self._advance()
        else:
            self._check_game_over()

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
        fare = 0
        if terminal.owner not in (None, player):
            fare = self.economy.rent_for(terminal)
            self._spend(fare)
            terminal.owner.credits += fare
        player.position = destination
        self._record(Action.RIDE, player, terminal, fare)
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
        self._record(Action.MOVE, player, property_)
        if property_.owner not in (None, player):
            owner = property_.owner
            rent = self.economy.rent_for(property_)
            if rent:
                self._record(Action.RENT, player, property_, rent)
            owner.credits += self._charge(player, rent)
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
        self._record(Action.BUY, self.current_player, property_)

    def build(self, property_: Property, building: type[Building]) -> None:
        """Start a building. It gets one round closer to working each time its owner's turn starts."""
        self._require_own(property_)
        if self.round < balance.BUILD_FIRST_ROUND:
            raise IllegalAction(f"Building starts in round {balance.BUILD_FIRST_ROUND}")
        if not property_.can_build(building):
            raise IllegalAction("That building cannot be built there")
        cost = self.economy.build_cost_for(self.current_player, property_, building)
        self._spend(cost, Purchase.BUILDING)
        if building.made_from:
            property_.buildings.clear()  # It takes the place of all four.
        new = building()
        new.rounds_left = building.construction_rounds
        property_.buildings.append(new)
        self._record(
            Action.BUILD, self.current_player, property_, detail=building.__name__
        )

    def add_perk(self, property_: Property, perk: Perk) -> None:
        self._require_own(property_)
        if not property_.can_add_perk(perk):
            raise IllegalAction("That perk cannot be added there")
        self._spend(perk.cost, Purchase.PERK)
        property_.perks[perk] += 1
        if perk is not Perk.SECURITY:  # Rivals must not know about security.
            self._record(Action.PERK, self.current_player, property_, detail=perk.name)

    def sabotage_cost_for(self, kind: Sabotage) -> int:
        """Cost of the current player's next sabotage, before vouchers."""
        extra = balance.DAMAGE_EXTRA_COST if kind is Sabotage.DAMAGE else 0
        return self.sabotage_cost + extra

    def sabotage(self, property_: Property, kind: Sabotage) -> None:
        """Pay agents to attack another player's buildings some turns from now.

        A user interface must keep this secret; sabotage_reports holds what is public.
        """
        self._require_phase(Phase.MOVE, Phase.MANAGE)
        if self.round < balance.SABOTAGE_FIRST_ROUND:
            raise IllegalAction(f"Sabotage starts in round {balance.SABOTAGE_FIRST_ROUND}")
        if not self.sabotages_left:
            raise IllegalAction("You have no sabotages left this turn")
        victim = property_.owner
        if victim in (None, self.current_player):
            raise IllegalAction("You can sabotage only another player's property")
        if not property_.buildings:
            raise IllegalAction("There are no buildings to sabotage there")
        self._spend(self.sabotage_cost_for(kind), Purchase.SABOTAGE)
        self.sabotages_left -= 1
        self.sabotage_cost += balance.SABOTAGE_COST_INCREASE
        delay = self.rng.randint(*self.SABOTAGE_DELAY)
        self._sabotage_orders.append(
            SabotageOrder(self.current_player, victim, property_, kind, delay)
        )

    def sell(self, property_: Property) -> None:
        """Sell a property, with everything on it, to the bank."""
        self._require_own(property_)
        if property_.mortgaged:
            raise IllegalAction("The bank already paid for that property")
        self.current_player.credits += property_.resale_value
        property_.return_to_bank()
        self._record(Action.SELL, self.current_player, property_)

    def redeem(self, property_: Property) -> None:
        """Pay off a mortgage, so the property works again."""
        self._require_own(property_)
        if not property_.mortgaged:
            raise IllegalAction("That property is not mortgaged")
        self._spend(property_.redeem_cost)
        property_.mortgaged = False
        self._record(Action.REDEEM, self.current_player, property_)

    def end_turn(self) -> None:
        self._require_phase(Phase.MANAGE)
        self._advance()

    def _advance(self) -> None:
        if self._check_game_over():
            return
        players = self._active_count()
        for property_ in self.board.squares.values():
            property_.finish_turn(players)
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
        for property_ in self.board.owned_by(player):
            for building in property_.buildings:
                building.rounds_left = max(0, building.rounds_left - 1)
        self.has_ridden = False
        self.sabotages_left = self.rng.randint(*self.SABOTAGES_PER_TURN)
        self.sabotage_cost = balance.SABOTAGE_COST
        self.phase = Phase.ROLL

    def _finish_round(self) -> None:
        self._record(Action.INCOME)
        active = [p for p in self.players if not p.bankrupt]
        for player in active:
            player.credits += self.economy.income_for(player)
            for property_type in player.boosted_rounds:
                player.boosted_rounds[property_type] = max(
                    0, player.boosted_rounds[property_type] - 1
                )
        self._collect_mall_fees(active)
        if self._check_game_over():
            return
        if self.round == self.tax_round:
            self._record(Action.TAX)
            for player in active:
                self._charge(player, self.economy.tax_for(player))
                player.has_higher_tax = False
        self.round += 1

    def _collect_mall_fees(self, players: list[Player]) -> None:
        for owner in players:
            fee = self.economy.mall_fee_for(owner)
            if not fee:
                continue
            self._record(Action.MALL_FEE, owner, amount=fee)
            for rival in players:
                if rival is not owner and not rival.bankrupt:
                    owner.credits += self._charge(rival, fee)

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
        self.log.append(EventReport(self.round, event, recipient))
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
            culprit = saboteur if caught else None
            if order.kind is Sabotage.DAMAGE:
                rounds, repairs = balance.REPAIR_ROUNDS, property_.repair_cost
            else:
                rounds, repairs = self.rng.randint(*balance.DISRUPTION_ROUNDS), None
            self.log.append(
                SabotageReport(
                    self.round, victim, property_, order.kind, culprit, rounds, repairs
                )
            )
            property_.disrupt(rounds, self._active_count())
            if repairs:
                self._charge(victim, repairs)
            if caught:
                self._charge(saboteur, balance.SABOTAGE_FINE)

    def _check_game_over(self) -> bool:
        if self._active_count() <= 1:
            self.phase = Phase.GAME_OVER
            return True
        return False

    def _active_count(self) -> int:
        return sum(not p.bankrupt for p in self.players)

    def _charge(self, player: Player, amount: int) -> int:
        """Collect a mandatory payment and return what the player could pay."""
        if amount > player.credits:
            self._cover_debt(player, amount)
        paid = min(amount, player.credits)
        player.credits -= paid
        if paid < amount and not player.bankrupt:
            self._remove(player, Action.OUT)
        return paid

    def _cover_debt(self, player: Player, debt: int) -> None:
        """Sell the player's buildings, then mortgage properties, until they can pay."""
        collateral = self.economy.collateral_for(player)
        if player.credits + collateral < debt:
            player.credits += collateral  # All of it goes to the debt, and they are out.
            return
        self._record(Action.DEBT, player, amount=debt)
        owned = self.board.owned_by(player)
        buildings = [(p.debt_sale_value(b), p, b) for p in owned for b in p.buildings]
        while player.credits < debt and buildings:
            value, property_, building = self._take_best(buildings, debt - player.credits)
            property_.remove_building(building)
            player.credits += value
            self._record(
                Action.DEBT_SALE, player, property_, value, detail=type(building).__name__
            )
        lands = [(p.mortgage_value, p) for p in owned if not p.mortgaged]
        while player.credits < debt:
            value, property_ = self._take_best(lands, debt - player.credits)
            property_.mortgaged = True
            player.credits += value
            self._record(Action.MORTGAGE, player, property_, value)

    @staticmethod
    def _take_best(goods: list[tuple], needed: int) -> tuple:
        """Remove and return the cheapest item that is enough, or else the most valuable."""
        enough = [item for item in goods if item[0] >= needed]
        best = (
            min(enough, key=lambda item: item[0])
            if enough
            else max(goods, key=lambda item: item[0])
        )
        goods.remove(best)
        return best

    def _remove(self, player: Player, reason: Action) -> None:
        player.bankrupt = True
        for property_ in self.board.owned_by(player):
            property_.return_to_bank()
        self._record(reason, player)

    def _record(
        self,
        action: Action,
        player: Player | None = None,
        property_: Property | None = None,
        amount: int | None = None,
        detail: str | None = None,
    ) -> None:
        self.log.append(LogEntry(self.round, action, player, property_, amount, detail))

    def _spend(self, amount: int, purchase: Purchase | None = None) -> None:
        """Take an optional payment, using a voucher if the player has one for it."""
        player = self.current_player
        if purchase is not None:
            amount = self.price_for(player, amount, purchase)
        if amount > player.credits:
            raise IllegalAction("Not enough credits")
        player.credits -= amount
        if purchase is not None and player.vouchers[purchase]:
            player.vouchers[purchase] -= 1

    def _require_phase(self, *phases: Phase) -> None:
        if self.phase not in phases:
            needed = " or ".join(phase.name for phase in phases)
            raise IllegalAction(f"This needs phase {needed}, not {self.phase.name}")

    def _require_own(self, property_: Property) -> None:
        self._require_phase(Phase.MOVE, Phase.MANAGE)
        if property_.owner is not self.current_player:
            raise IllegalAction("You do not own that property")
