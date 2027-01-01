import copy
import json
import unittest
from random import Random

from game.board import Position
from game.buildings import House
from game.game import Game, IllegalAction, Phase, Sabotage
from game.player import Purchase
from game.properties import Perk, Residential
from game.view import BUILDINGS, view_for


def play_randomly(game: Game, rng: Random, turns: int) -> None:
    for _ in range(turns):
        if game.phase is Phase.GAME_OVER:
            return
        player = game.current_player
        game.move(rng.choice(sorted(game.roll())))
        if game.phase is not Phase.MANAGE or game.current_player is not player:
            continue
        squares = list(game.board.squares.values())
        attempts = [game.buy]
        for property_ in rng.sample(squares, 20):
            building = rng.choice(list(BUILDINGS.values()))
            attempts += [
                lambda p=property_, b=building: game.build(p, b),
                lambda p=property_: game.add_perk(p, rng.choice(list(Perk))),
                lambda p=property_: game.sabotage(p, rng.choice(list(Sabotage))),
            ]
        for attempt in attempts:
            try:
                attempt()
            except IllegalAction:
                pass
        game.end_turn()


class ViewTest(unittest.TestCase):
    def test_a_rivals_secrets_never_change_what_a_player_sees(self):
        for seed in range(30):
            game = Game(["Ana", "Ben", "Eva"], Random(seed))
            play_randomly(game, Random(seed), 30)
            for index, viewer in enumerate(game.players):
                before = json.dumps(view_for(game, viewer))
                changed = copy.deepcopy(game)
                for rival in changed.players[:index] + changed.players[index + 1 :]:
                    rival.credits += 777
                    rival.vouchers.update(Purchase)
                    rival.boosted_rounds[Residential] += 1
                    rival.has_higher_tax = not rival.has_higher_tax
                    for property_ in changed.board.owned_by(rival):
                        property_.perks[Perk.SECURITY] = (property_.perks[Perk.SECURITY] + 1) % 4
                if changed.current_player is not changed.players[index]:
                    changed.sabotages_left += 1
                    changed.sabotage_cost += 1
                changed._sabotage_orders.clear()
                changed._rolls_to_global_event += 1
                self.assertEqual(json.dumps(view_for(changed, changed.players[index])), before)

    def test_rivals_see_nothing_when_a_sabotage_or_security_is_bought(self):
        game = Game(["Ana", "Ben"], Random(1))
        ana, ben = game.players
        homes = [p for p in game.board.squares.values() if isinstance(p, Residential)][:2]
        for home, owner in zip(homes, (ana, ben)):
            home.owner = owner
            home.buildings.append(House())
        game.round = 4
        game.phase = Phase.MANAGE
        before = view_for(game, ben)
        game.sabotage(homes[1], Sabotage.DAMAGE)
        game.add_perk(homes[0], Perk.SECURITY)
        self.assertEqual(view_for(game, ben), before)

    def test_personal_events_reach_only_their_player(self):
        game = Game(["Ana", "Ben"], Random(1))
        ana, ben = game.players
        game._run_event([ana], ana)
        game._run_event([ana, ben], None)
        self.assertEqual(len(view_for(game, ana)["log"]), 2)
        self.assertEqual(len(view_for(game, ben)["log"]), 1)

    def test_shown_prices_are_the_prices_paid(self):
        for seed in range(20):
            game = Game(["Ana", "Ben"], Random(seed))
            ana = game.current_player
            ana.vouchers.update(Purchase)
            for service in [p for p in game.board.squares.values() if type(p).__name__ == "Service"][:2]:
                service.owner = ana
            ana.position = next(
                at for at, p in game.board.squares.items() if isinstance(p, Residential)
            )
            home = game.board.property_at(ana.position)
            game.phase = Phase.MANAGE
            game.round = 6

            def shown():
                squares = view_for(game, ana)["squares"]
                return next(s for s in squares if s["position"] == ana.position)

            for price, act in (
                (lambda: shown()["price"], game.buy),
                (lambda: shown()["build_costs"]["House"], lambda: game.build(home, House)),
                (lambda: shown()["build_costs"]["House"], lambda: game.build(home, House)),
                (
                    lambda: shown()["perk_costs"]["SECURITY"],
                    lambda: game.add_perk(home, Perk.SECURITY),
                ),
            ):
                expected, before = price(), ana.credits
                act()
                self.assertEqual(before - ana.credits, expected)


class LeaveTest(unittest.TestCase):
    def test_leaving_returns_properties_and_passes_the_turn(self):
        game = Game(["Ana", "Ben", "Eva"], Random(1))
        ana, ben, eva = game.players
        square = game.board.property_at(Position(0, 0))
        square.owner = ana
        game.leave(ana)
        self.assertIsNone(square.owner)
        self.assertIs(game.current_player, ben)
        self.assertIs(game.phase, Phase.ROLL)
        game.leave(eva)
        self.assertIs(game.winner, ben)
        with self.assertRaises(IllegalAction):
            game.leave(ben)

    def test_leaving_on_another_players_turn_does_not_interrupt_it(self):
        game = Game(["Ana", "Ben", "Eva"], Random(1))
        game.roll()
        game.leave(game.players[1])
        self.assertIs(game.phase, Phase.MOVE)
        game.move(min(game.board.destinations(game.current_player.position, game.dice)))
        game.end_turn()
        self.assertIs(game.current_player, game.players[2])


if __name__ == "__main__":
    unittest.main()
