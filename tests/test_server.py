import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from game import balance
from game.events import BonusMoney, Voucher
from game.game import EventReport, Phase, Sabotage, SabotageReport
from game.player import Purchase
from game.properties import Residential
from server import rooms
from server.app import create_app
from server.rooms import MAX_MISSED_TURNS, TURN_SECONDS, Room, RoomError


class RoomTest(unittest.TestCase):
    def setUp(self):
        # Random events stop the clock.
        for name, value in (
            ("PERSONAL_EVENT_PERCENT", 0),
            ("GLOBAL_EVENT_ROLLS", (10**9, 10**9)),
        ):
            patcher = patch.object(balance, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def start(self, *names):
        room = Room()
        seats = [room.join(name) for name in names]
        room.act(seats[0], {"action": "start"}, now=0)
        return room, seats

    def test_lobby_refuses_bad_requests(self):
        room = Room()
        ana = room.join("  Ana ")
        ben = room.join("Ben")
        for name, code in (("ANA", "name_taken"), (" ", "bad_name"), ("x" * 17, "bad_name")):
            with self.assertRaisesRegex(RoomError, code):
                room.join(name)
        with self.assertRaisesRegex(RoomError, "only_host"):
            room.act(ben, {"action": "start"}, 0)
        room.act(ben, {"action": "leave"}, 0)
        with self.assertRaisesRegex(RoomError, "too_few_players"):
            room.act(ana, {"action": "start"}, 0)
        for name in ("B", "C", "D"):
            room.join(name)
        with self.assertRaisesRegex(RoomError, "room_full"):
            room.join("E")
        room.act(ana, {"action": "start"}, 0)
        with self.assertRaisesRegex(RoomError, "game_started"):
            room.join("E")

    def test_each_player_has_a_different_piece(self):
        room = Room()
        ana, ben = room.join("Ana"), room.join("Ben")
        first = ana.piece
        self.assertNotEqual(first, ben.piece)
        room.act(ana, {"action": "choose_piece", "piece": "Duck"}, 0)
        room.act(ana, {"action": "choose_piece", "piece": "Duck"}, 0)
        with self.assertRaisesRegex(RoomError, "piece_taken"):
            room.act(ben, {"action": "choose_piece", "piece": "Duck"}, 0)
        for piece in ("Dragon", None, []):
            with self.subTest(piece=piece), self.assertRaisesRegex(RoomError, "bad_request"):
                room.act(ben, {"action": "choose_piece", "piece": piece}, 0)
        room.act(ben, {"action": "choose_piece", "piece": first}, 0)
        eva = room.join("Eva")
        self.assertEqual(len({ana.piece, ben.piece, eva.piece}), 3)
        room.act(ana, {"action": "start"}, 0)
        with self.assertRaisesRegex(RoomError, "bad_request"):
            room.act(ana, {"action": "choose_piece", "piece": "Train"}, 0)
        pieces = [seat["piece"] for seat in room.view(ben, set())["seats"]]
        self.assertEqual(pieces, ["Duck", first, eva.piece])

    def test_malformed_and_out_of_turn_actions_change_nothing(self):
        room, (ana, ben) = self.start("Ana", "Ben")
        with self.assertRaisesRegex(RoomError, "not_your_turn"):
            room.act(ben, {"action": "roll"}, 1)
        for message in (
            {},
            {"action": "fly"},
            {"action": "move"},
            {"action": "move", "x": 99, "y": 0},
            {"action": "move", "x": [], "y": 0},
            {"action": "build", "x": 0, "y": 0, "building": "Castle"},
            {"action": "sabotage", "x": 0, "y": 0, "kind": {}},
        ):
            with self.subTest(message=message), self.assertRaisesRegex(RoomError, "bad_request"):
                room.act(ana, message, 1)
        self.assertIs(room.game.phase, Phase.ROLL)

    def test_clock_plays_for_absent_players_until_they_are_out(self):
        room, _ = self.start("Ana", "Ben")
        game = room.game
        now = 0
        for turn in range(2 * (MAX_MISSED_TURNS - 1)):
            player = game.current_player
            self.assertFalse(room.tick(now + TURN_SECONDS - 1, True))
            now += TURN_SECONDS
            self.assertTrue(room.tick(now, True))
            self.assertIsNot(game.current_player, player)
        self.assertTrue(room.tick(now + TURN_SECONDS, True))
        self.assertEqual(game.winner.name, "Ben")
        self.assertFalse(room.tick(now + 9 * TURN_SECONDS, True))

    def test_acting_resets_missed_turns_and_clock_covers_the_whole_turn(self):
        room, (ana, ben) = self.start("Ana", "Ben")
        ana.missed_turns = MAX_MISSED_TURNS - 1
        room.act(ana, {"action": "roll"}, now=60)
        self.assertEqual(room.deadline, TURN_SECONDS)
        self.assertTrue(room.tick(TURN_SECONDS, True))
        self.assertEqual(ana.missed_turns, 0)
        self.assertIs(room.game.current_player, room.game.players[1])
        self.assertEqual(room.deadline, 2 * TURN_SECONDS)

    def test_clock_stops_while_everyone_sees_news(self):
        room, (ana, ben) = self.start("Ana", "Ben")
        game = room.game
        report = SabotageReport(1, game.players[0], None, Sabotage.DAMAGE, None)
        event = EventReport(1, BonusMoney(), game.players[0])
        secret = EventReport(1, Voucher(Purchase.SABOTAGE), game.players[0])
        one, two = 1.5 + 7, 1.5 + 2 * 7
        # For each action: when, what it logs, until when the clock stops and the deadline.
        for action, now, news, paused_until, deadline in (
            ("roll", 20, [secret], 0, 90),
            ("roll", 30, [event, event], 30 + two, 90 + two),
            ("roll", 40, [report], 30 + two + one, 90 + two + one),
            # The next turn starts while the news is still on screen.
            ("end_turn", 50, [], 30 + two + one, 30 + two + one + TURN_SECONDS),
            ("end_turn", 200, [report] * 5, 200 + 1.5 + 3 * 7, 200 + 1.5 + 3 * 7 + TURN_SECONDS),
        ):
            def act(news=news, ends=action == "end_turn"):
                game.log.extend(news)
                if ends:
                    game.phase = Phase.ROLL
                    game._advance()

            with self.subTest(now=now), patch.object(game, action, act):
                seat = room.seats[game.players.index(game.current_player)]
                room.act(seat, {"action": action}, now)
                self.assertEqual((room.paused_until, room.deadline), (paused_until, deadline))
        self.assertFalse(room.tick(room.deadline - 1, True))

    def test_clock_pauses_while_nobody_is_connected(self):
        room, _ = self.start("Ana", "Ben")
        room.tick(10, False)
        self.assertFalse(room.tick(10_000, False))
        room.tick(20_000, True)
        self.assertEqual(room.deadline, 20_000 + TURN_SECONDS)
        self.assertIs(room.game.current_player, room.game.players[0])

    def test_absent_player_moves_to_the_cheapest_square(self):
        room, _ = self.start("Ana", "Ben")
        game, (ana, ben) = room.game, room.game.players
        for property_ in game.board.squares.values():
            property_.owner = ben
            property_.buildings = [rooms.BUILDINGS["House"]() for _ in range(3)]
        game.roll()
        cheapest = max(game.board.destinations(ana.position, game.dice))
        game.board.squares[cheapest] = Residential(1)
        game.board.property_at(cheapest).owner = ben
        room.tick(TURN_SECONDS, True)
        self.assertEqual(ana.position, cheapest)


class ServerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "rooms.sqlite3"

    def client(self):
        return TestClient(create_app(self.database))

    def create_and_join(self, client, *names):
        first = client.post("/api/rooms", json={"name": names[0]}).json()
        code = first["code"]
        others = [
            client.post(f"/api/rooms/{code.lower()}/players", json={"name": name}).json()
            for name in names[1:]
        ]
        return code, [first["token"]] + [other["token"] for other in others]

    def receive_until(self, socket, condition):
        for _ in range(50):
            message = socket.receive_json()
            if "view" in message and condition(message["view"]):
                return message["view"]
        self.fail("The expected view never arrived")

    def test_browsers_check_for_a_new_version_of_every_file(self):
        with self.client() as client:
            for path in ("/", "/app.js", "/icons/Hat.svg"):
                first = client.get(path)
                again = client.get(path, headers={"if-none-match": first.headers["etag"]})
                self.assertEqual((first.status_code, again.status_code), (200, 304))
                for response in (first, again):
                    self.assertEqual(response.headers["cache-control"], "no-cache")

    def test_players_share_a_game_that_survives_a_restart(self):
        with self.client() as client:
            code, tokens = self.create_and_join(client, "Ana", "Ben")
            path = f"/api/rooms/{code}/play"
            with client.websocket_connect(path) as ana, client.websocket_connect(path) as ben:
                ana.send_text(tokens[0])
                ben.send_text(tokens[1])
                self.receive_until(ana, lambda v: all(s["connected"] for s in v["seats"]))
                ana.send_json({"action": "start"})
                self.receive_until(ben, lambda v: v["game"])
                ana.send_json({"action": "roll"})
                view = self.receive_until(ana, lambda v: v["game"] and v["game"]["destinations"])
                x, y = view["game"]["destinations"][0]
                ana.send_json({"action": "move", "x": x, "y": y})
                seen = self.receive_until(ben, lambda v: v["game"]["phase"] == "MANAGE")
                self.assertEqual(seen["game"]["players"][0]["position"], [x, y])
                self.assertNotIn("credits", seen["game"]["players"][0])
        with self.client() as client:
            with client.websocket_connect(f"/api/rooms/{code}/play") as ben:
                ben.send_text(tokens[1])
                view = self.receive_until(ben, lambda v: True)
                self.assertEqual(view["game"]["phase"], "MANAGE")
                self.assertEqual(view["game"]["players"][0]["position"], [x, y])

    @patch.object(balance, "SABOTAGE_FIRST_ROUND", 1)
    def test_a_rival_hears_nothing_about_a_sabotage(self):
        with self.client() as client:
            code, tokens = self.create_and_join(client, "Ana", "Ben")
            hub = client.app.state.hub
            room = hub.rooms[code]
            path = f"/api/rooms/{code}/play"
            with client.websocket_connect(path) as ana, client.websocket_connect(path) as ben:
                ana.send_text(tokens[0])
                ben.send_text(tokens[1])
                ana.send_json({"action": "start"})
                self.receive_until(ana, lambda v: v["game"])
                self.receive_until(ben, lambda v: v["game"])
                game = room.game
                position, target = next(
                    (at, p) for at, p in game.board.squares.items() if p.build_cost_change
                )

                def prepare_target():
                    game.phase = Phase.MANAGE
                    target.owner = game.players[1]
                    target.buildings.append(rooms.BUILDINGS["House"]())
                    hub.notify(room)

                client.portal.call(prepare_target)
                self.receive_until(ben, lambda v: v["game"]["phase"] == "MANAGE")
                x, y = position
                ana.send_json({"action": "sabotage", "x": x, "y": y, "kind": "DAMAGE"})
                self.receive_until(ana, lambda v: v["game"]["private"]["credits"] < 1500)
                ana.send_json({"action": "end_turn"})
                # The first thing Ben hears after the sabotage is the end of the turn.
                message = ben.receive_json()
                self.assertEqual(message["view"]["game"]["current_player"], 1)

    def test_errors_reach_only_the_player_who_caused_them(self):
        with self.client() as client:
            code, tokens = self.create_and_join(client, "Ana", "Ben")
            for room_code, token, error in (
                ("ZZZZZ", tokens[0], "room_not_found"),
                (code, "wrong", "unknown_player"),
                (code, "ñ", "unknown_player"),
            ):
                with client.websocket_connect(f"/api/rooms/{room_code}/play") as socket:
                    socket.send_text(token)
                    self.assertEqual(socket.receive_json(), {"error": error})
            with client.websocket_connect(f"/api/rooms/{code}/play") as ana:
                ana.send_text(tokens[0])
                ana.receive_json()
                for text in ("not json", "[]", '{"action": "roll"}'):
                    ana.send_text(text)
                    self.assertEqual(ana.receive_json(), {"error": "bad_request"})
            response = client.post("/api/rooms/ZZZZZ/players", json={"name": "Eva"})
            self.assertEqual((response.status_code, response.json()["detail"]), (400, "room_not_found"))
            rooms_before = len(client.app.state.hub.rooms)
            self.assertEqual(client.post("/api/rooms", json={"name": " "}).status_code, 400)
            self.assertEqual(len(client.app.state.hub.rooms), rooms_before)


if __name__ == "__main__":
    unittest.main()
