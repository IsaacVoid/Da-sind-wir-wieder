"""A room of players and their game. Nothing here knows about the network."""

import secrets
from random import Random

from game.board import Position
from game.game import EventReport, Game, Phase, Sabotage, SabotageReport
from game.player import Player
from game.properties import Perk
from game.view import BUILDINGS, view_for

MIN_PLAYERS = 2
MAX_PLAYERS = 4
MAX_NAME_LENGTH = 16
TURN_SECONDS = 90
MAX_MISSED_TURNS = 3
NEWS_SECONDS = 7  # How long the page shows each random event or sabotage.
MAX_NEWS = 3  # The page shows only the last ones of those that arrive together.
NEWS_DELAY_SECONDS = 1.5  # The dice land first, and the view takes a moment to arrive.
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
# Each one is a drawing in web/icons.
PIECES = (
    "Hat",
    "Car",
    "Cat",
    "Briefcase",
    "TopHat",
    "Duck",
    "Dog",
    "Rocket",
    "Penguin",
    "Raccoon",
    "Train",
)


class RoomError(Exception):
    """A request the room refuses. The page has a sentence for each code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class Seat:
    def __init__(self, name: str, piece: str) -> None:
        self.name = name
        self.piece = piece
        self.token = secrets.token_urlsafe(24)
        self.missed_turns = 0


class Room:
    # The clock stands still until then. The default also covers rooms saved before it paused.
    paused_until = 0.0

    def __init__(self) -> None:
        self.code = "".join(secrets.choice(CODE_LETTERS) for _ in range(5))
        self.seats: list[Seat] = []
        self.game: Game | None = None
        self.deadline: float | None = None  # None while nobody is connected.
        self.updated_at = 0.0
        self._turn: tuple[int, Player] | None = None

    def __setstate__(self, state: dict) -> None:
        self.__dict__.update(state)
        # Rooms saved before players could choose gave each seat its own piece.
        for seat, piece in zip(self.seats, PIECES):
            vars(seat).setdefault("piece", piece)

    def join(self, name: str) -> Seat:
        name = " ".join(name.split())
        if not 1 <= len(name) <= MAX_NAME_LENGTH:
            raise RoomError("bad_name")
        if self.game:
            raise RoomError("game_started")
        if len(self.seats) >= MAX_PLAYERS:
            raise RoomError("room_full")
        if name.casefold() in (seat.name.casefold() for seat in self.seats):
            raise RoomError("name_taken")
        taken = {seat.piece for seat in self.seats}
        self.seats.append(Seat(name, next(p for p in PIECES if p not in taken)))
        return self.seats[-1]

    def seat_for(self, token: str) -> Seat:
        for seat in self.seats:
            if secrets.compare_digest(seat.token.encode(), token.encode()):
                return seat
        raise RoomError("unknown_player")

    def act(self, seat: Seat, message: dict, now: float) -> None:
        """Carry out what a player asked for."""
        action = message.get("action")
        logged = len(self.game.log) if self.game else 0
        if self.game is None:
            self._act_in_lobby(seat, action, message)
        else:
            self._act_in_game(seat, action, message)
            seat.missed_turns = 0
        self._restart_clock_on_new_turn(now)
        self._pause_for_news(logged, now)

    def tick(self, now: float, anyone_connected: bool) -> bool:
        """Play for a player who ran out of time. Returns whether anything changed."""
        if self.game is None or self.game.phase is Phase.GAME_OVER:
            return False
        if not anyone_connected:
            changed = self.deadline is not None
            self.deadline = None
            return changed
        if self.deadline is None:
            self._start_clock(now)
            return True
        if now < self.deadline:
            return False
        logged = len(self.game.log)
        self._play_for_absent_player()
        self._restart_clock_on_new_turn(now)
        self._pause_for_news(logged, now)
        return True

    def view(self, seat: Seat, connected: set[str]) -> dict:
        view = {
            "code": self.code,
            "seats": [
                {"name": s.name, "piece": s.piece, "connected": s.token in connected}
                for s in self.seats
            ],
            "you": self.seats.index(seat),
            "can_start": seat is self.seats[0] and len(self.seats) >= MIN_PLAYERS,
            "max_players": MAX_PLAYERS,
            "pieces": PIECES,
            "news_seconds": NEWS_SECONDS,
            "max_news": MAX_NEWS,
            "game": None,
            "deadline": None,
            "paused_until": self.paused_until,
        }
        if self.game:
            view["game"] = view_for(self.game, self._player(seat))
            if self.game.phase is not Phase.GAME_OVER:
                view["deadline"] = self.deadline
        return view

    def _player(self, seat: Seat) -> Player:
        return self.game.players[self.seats.index(seat)]

    def _act_in_lobby(self, seat: Seat, action: str, message: dict) -> None:
        if action == "leave":
            self.seats.remove(seat)
        elif action == "choose_piece":
            piece = message.get("piece")
            if piece not in PIECES:
                raise RoomError("bad_request")
            if any(s.piece == piece for s in self.seats if s is not seat):
                raise RoomError("piece_taken")
            seat.piece = piece
        elif action == "start":
            if seat is not self.seats[0]:
                raise RoomError("only_host")
            if len(self.seats) < MIN_PLAYERS:
                raise RoomError("too_few_players")
            self.game = Game([s.name for s in self.seats], Random())
        else:
            raise RoomError("bad_request")

    def _act_in_game(self, seat: Seat, action: str, message: dict) -> None:
        game, player = self.game, self._player(seat)
        if action == "leave":
            game.leave(player)
            return
        if player is not game.current_player:
            raise RoomError("not_your_turn")
        if action == "roll":
            game.roll()
        elif action == "buy":
            game.buy()
        elif action == "end_turn":
            game.end_turn()
        elif action in ("move", "ride", "build", "perk", "sabotage", "sell", "redeem"):
            try:
                position = Position(message["x"], message["y"])
                property_ = game.board.property_at(position)
                if action == "build":
                    building = BUILDINGS[message["building"]]
                elif action == "perk":
                    perk = Perk[message["perk"]]
                elif action == "sabotage":
                    kind = Sabotage[message["kind"]]
            except (KeyError, TypeError):
                raise RoomError("bad_request") from None
            if action == "move":
                game.move(position)
            elif action == "ride":
                game.ride(position)
            elif action == "build":
                game.build(property_, building)
            elif action == "perk":
                game.add_perk(property_, perk)
            elif action == "sabotage":
                game.sabotage(property_, kind)
            elif action == "redeem":
                game.redeem(property_)
            else:
                game.sell(property_)
        else:
            raise RoomError("bad_request")

    def _play_for_absent_player(self) -> None:
        game, player = self.game, self.game.current_player
        seat = self.seats[game.players.index(player)]
        if game.phase is Phase.ROLL:
            seat.missed_turns += 1
            if seat.missed_turns >= MAX_MISSED_TURNS:
                game.leave(player)
                return
            game.roll()
        if game.phase is Phase.MOVE:
            game.move(
                min(game.board.destinations(player.position, game.dice), key=self._rent_at)
            )
        if game.phase is Phase.MANAGE and game.current_player is player:
            game.end_turn()

    def _rent_at(self, position: Position) -> tuple[int, Position]:
        property_ = self.game.board.property_at(position)
        if property_.owner in (None, self.game.current_player):
            return 0, position
        return self.game.economy.rent_for(property_), position

    def _restart_clock_on_new_turn(self, now: float) -> None:
        if self.game is None:
            return
        turn = self.game.round, self.game.current_player
        if turn != self._turn:
            self._turn = turn
            self._start_clock(now)

    def _start_clock(self, now: float) -> None:
        # News from the turn before can still be on screen.
        self.deadline = max(now, self.paused_until) + TURN_SECONDS

    def _pause_for_news(self, logged: int, now: float) -> None:
        """Stop the clock while the page shows what was logged after the first entries.

        A secret event does not stop it, because rivals would notice.
        """
        if self.game is None:
            return
        news = sum(
            isinstance(entry, SabotageReport)
            or (isinstance(entry, EventReport) and not entry.secret)
            for entry in self.game.log[logged:]
        )
        if not news:
            return
        start = max(now, self.paused_until)
        self.paused_until = start + NEWS_DELAY_SECONDS + min(news, MAX_NEWS) * NEWS_SECONDS
        if self.deadline is not None:
            self.deadline += self.paused_until - start
