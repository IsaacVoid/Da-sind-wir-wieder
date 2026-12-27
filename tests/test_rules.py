import unittest
from collections import Counter
from random import Random
from unittest.mock import patch

from game import balance
from game.board import Board, Position
from game.buildings import AdministrativeBuilding, Factory, House, Store
from game.economy import Economy
from game.game import Game, IllegalAction, Phase
from game.properties import Commercial, Industrial, Perk, Residential, TransportTerminal


def residential_board() -> Board:
    return Board({Position(x, y): Residential(1) for x in range(7) for y in range(7)})


class BoardTest(unittest.TestCase):
    def test_shuffled_board_fills_the_grid_with_the_documented_counts(self):
        board = Board.shuffled(Random(1))
        self.assertEqual(len(board.squares), 49)
        counts = Counter(type(p).__name__ for p in board.squares.values())
        self.assertEqual(
            counts,
            {
                "Residential": 19,
                "Commercial": 8,
                "Industrial": 8,
                "Administrative": 6,
                "TransportTerminal": 4,
                "Service": 4,
            },
        )

    def test_dice_split_across_axes_or_add_up_in_one_direction(self):
        self.assertEqual(
            residential_board().destinations(Position(0, 0), (2, 3)),
            {(2, 3), (3, 2), (5, 0), (0, 5)},
        )

    def test_every_square_has_a_move_for_every_roll(self):
        board = residential_board()
        for start in board.squares:
            for first in (1, 2, 3):
                for second in (1, 2, 3):
                    self.assertTrue(board.destinations(start, (first, second)))


class EconomyTest(unittest.TestCase):
    def test_factory_boost_matches_the_documented_examples(self):
        for factories, boost in {0: 0, 4: 40, 5: 48, 9: 78, 20: 120, 21: 120}.items():
            with self.subTest(factories=factories):
                self.assertEqual(Economy.store_boost_percent(factories), boost)

    def test_land_type_changes_build_cost(self):
        with patch.object(House, "cost", 100), patch.object(Factory, "cost", 200):
            self.assertEqual(Residential(1).build_cost(House), 75)
            self.assertEqual(Commercial(1).build_cost(House), 110)
            self.assertEqual(Industrial(1).build_cost(Factory), 100)
        self.assertFalse(TransportTerminal(1).can_build(House))

    def test_luxury_finishes_raise_rent(self):
        home = Residential(1)
        home.buildings.append(House())
        home.perks.add(Perk.LUXURY_FINISHES)
        with patch.object(House, "rent", 80):
            self.assertEqual(home.rent(), 100)

    def test_administrative_buildings_lower_only_their_owners_tax(self):
        game = Game(["Ana", "Ben"], Random(1), residential_board())
        ana, ben = game.players
        for x in range(2):
            game.board.property_at(Position(x, 0)).owner = ana
            game.board.property_at(Position(x, 1)).owner = ben
        office = game.board.property_at(Position(0, 0))
        with patch.object(balance, "TAX_PER_PROPERTY", 100):
            office.buildings.append(AdministrativeBuilding())
            self.assertEqual(game.economy.tax_for(ana), 180)
            self.assertEqual(game.economy.tax_for(ben), 200)
            office.buildings.append(AdministrativeBuilding())
            self.assertEqual(game.economy.tax_for(ana), 162)

    def test_factories_boost_only_stores_of_the_same_owner(self):
        game = Game(["Ana", "Ben"], Random(1), residential_board())
        ana, ben = game.players
        shop = game.board.property_at(Position(0, 0))
        plant = game.board.property_at(Position(1, 0))
        shop.owner, plant.owner = ana, ben
        shop.buildings.append(Store())
        plant.buildings.append(Factory())
        with (
            patch.object(Store, "income", 100),
            patch.object(Factory, "income", 50),
            patch.dict(balance.PROPERTY_INCOME, {1: 0}),
        ):
            self.assertEqual(game.economy.income_for(ana), 100)
            plant.owner = ana
            self.assertEqual(game.economy.income_for(ana), 160)


class GameTest(unittest.TestCase):
    def setUp(self):
        self.game = Game(["Ana", "Ben"], Random(1), residential_board())
        self.ana, self.ben = self.game.players

    def take_turn(self, destination=None):
        options = self.game.roll()
        self.game.move(destination or min(options))

    def test_landing_on_a_house_pays_its_owner(self):
        self.take_turn()
        for property_ in self.game.board.squares.values():
            property_.owner = self.ana
            property_.buildings.append(House())
        self.game.end_turn()
        before = self.ana.credits, self.ben.credits
        self.take_turn()
        self.assertEqual(self.ana.credits, before[0] + House.rent)
        self.assertEqual(self.ben.credits, before[1] - House.rent)

    def test_income_arrives_each_round_and_tax_every_fourth(self):
        self.game.board.property_at(Position(0, 0)).owner = self.ana
        gains = []
        for _ in range(5):
            before = self.ana.credits
            for _ in range(2):
                self.take_turn()
                self.game.end_turn()
            gains.append(self.ana.credits - before)
        income = balance.PROPERTY_INCOME[1]
        taxed = income - balance.TAX_PER_PROPERTY
        self.assertEqual(gains, [income, income, income, taxed, income])

    def test_player_who_cannot_pay_rent_loses(self):
        home_board = self.game.board.squares.values()
        for property_ in home_board:
            property_.owner = self.ben
            property_.buildings.append(House())
        self.ana.credits = House.rent - 1
        self.take_turn()
        self.assertTrue(self.ana.bankrupt)
        self.assertEqual(self.game.phase, Phase.GAME_OVER)
        self.assertIs(self.game.winner, self.ben)

    def test_rejected_purchase_changes_nothing(self):
        self.take_turn()
        self.ana.credits = 0
        with self.assertRaises(IllegalAction):
            self.game.buy()
        self.assertEqual(self.ana.credits, 0)
        self.assertEqual(self.game.board.owned_by(self.ana), [])


if __name__ == "__main__":
    unittest.main()
