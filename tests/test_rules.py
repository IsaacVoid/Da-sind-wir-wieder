import unittest
from collections import Counter
from random import Random
from unittest.mock import patch

from game import balance
from game.board import Board, Position
from game.buildings import AdministrativeBuilding, Factory, House, Store
from game.economy import Economy
from game.events import (
    BonusMoney,
    HigherTax,
    IncomeBoost,
    Repairs,
    RepairScope,
    Voucher,
    draw_event,
)
from game.game import Game, IllegalAction, Phase, Sabotage
from game.player import Purchase
from game.properties import (
    Commercial,
    Industrial,
    Perk,
    Residential,
    Service,
    TransportTerminal,
)


def setUpModule():
    """Keep random events and the fixed income out of most tests, and fix the tax they expect."""
    for name, value in (
        ("PERSONAL_EVENT_PERCENT", 0),
        ("GLOBAL_EVENT_ROLLS", (10**9, 10**9)),
        ("ROUND_INCOME", 0),
        ("TAX_PERCENT", 10),
    ):
        patcher = patch.object(balance, name, value)
        patcher.start()
        unittest.addModuleCleanup(patcher.stop)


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
        home.perks[Perk.LUXURY_FINISHES] = 1
        with patch.object(House, "rent", 80):
            self.assertEqual(home.rent(), 100)

    def test_administrative_buildings_lower_only_their_owners_tax(self):
        game = Game(["Ana", "Ben"], Random(1), residential_board())
        ana, ben = game.players
        for x in range(2):
            game.board.property_at(Position(x, 0)).owner = ana
            game.board.property_at(Position(x, 1)).owner = ben
        office = game.board.property_at(Position(0, 0))
        # Two squares are worth 100 each, and the office costs 200 on this land.
        office.buildings.append(AdministrativeBuilding())
        self.assertEqual(game.economy.tax_for(ana), 36)
        self.assertEqual(game.economy.tax_for(ben), 20)
        office.buildings.append(AdministrativeBuilding())
        self.assertEqual(game.economy.tax_for(ana), 48)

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
        with patch.dict(Residential.prices, {1: 400}):
            for _ in range(9):
                before = self.ana.credits
                for _ in range(2):
                    self.take_turn()
                    self.game.end_turn()
                gains.append(self.ana.credits - before)
        # Income is 10, and the tax on land worth 400 is 40.
        self.assertEqual(gains, [10, 10, 10, -30, 10, 10, 10, -30, 10])

    def test_every_player_earns_the_round_income_with_or_without_properties(self):
        self.game.board.property_at(Position(0, 0)).owner = self.ana
        before = self.ana.credits, self.ben.credits
        with patch.object(balance, "ROUND_INCOME", 100):
            for _ in range(2):
                self.take_turn()
                self.game.end_turn()
        self.assertEqual(self.ana.credits - before[0], 110)
        self.assertEqual(self.ben.credits - before[1], 100)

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

    def test_each_service_lowers_only_its_owners_build_cost(self):
        squares = self.game.board.squares
        for x in range(3):
            squares[Position(x, 0)] = Service(1)
        squares[Position(0, 0)].owner = squares[Position(1, 0)].owner = self.ana
        squares[Position(2, 0)].owner = self.ben
        homes = {self.ana: squares[Position(0, 6)], self.ben: squares[Position(1, 6)]}
        # A 1000-credit house costs 750 on residential land.
        for player, cost in ((self.ana, 675), (self.ben, 712)):
            homes[player].owner = player
            self.take_turn(self.free_square())
            before = player.credits
            with patch.object(House, "cost", 1000):
                self.game.build(homes[player], House)
            self.assertEqual(before - player.credits, cost)
            self.game.end_turn()

    def test_building_and_selling_never_makes_a_profit(self):
        squares = self.game.board.squares
        for x in range(4):
            squares[Position(x, 0)] = Service(1)
            squares[Position(x, 0)].owner = self.ana
        plant = squares[Position(3, 5)] = Industrial(1)
        self.take_turn(self.free_square())
        before = self.ana.credits
        # Free land leaves only the buildings to lose money on.
        with patch.dict(Industrial.prices, {1: 0}):
            self.game.buy()
            for _ in range(balance.MAX_BUILDINGS_PER_PROPERTY):
                self.game.build(plant, Factory)
            self.game.sell(plant)
        self.assertLess(self.ana.credits, before)

    def free_square(self):
        """Pin the dice to 1 and 1, which reaches (3, 5) from the center."""
        self.game.rng = Random()
        self.game.rng.randint = lambda low, high: 1
        return Position(3, 5)


class TerminalTest(unittest.TestCase):
    A, B, C = Position(3, 3), Position(0, 0), Position(3, 5)

    def setUp(self):
        self.game = Game(["Ana", "Ben"], Random(1), residential_board())
        self.game.rng.randint = lambda low, high: 1
        self.ana, self.ben = self.game.players
        for position in (self.A, self.B, self.C):
            self.game.board.squares[position] = TransportTerminal(1)

    def own(self, player, *positions):
        for position in positions:
            self.game.board.property_at(position).owner = player

    def test_ride_charges_by_terminals_owned_then_the_turn_continues(self):
        self.own(self.ben, self.B, self.C)
        self.assertEqual(self.game.ride_destinations(), {self.B, self.C})
        self.game.ride(self.B)
        self.assertEqual(self.ana.credits, balance.STARTING_CREDITS - 40)
        self.assertEqual(self.ben.credits, balance.STARTING_CREDITS + 40)
        self.assertEqual(self.game.roll(), {(1, 1), (2, 0), (0, 2)})

    def test_own_and_unowned_terminals_are_free(self):
        self.own(self.ana, self.B)
        self.game.ride(self.B)
        self.game.roll()
        self.game.move(Position(1, 1))
        self.game.end_turn()
        self.game.ride(self.C)
        self.assertEqual(self.ana.credits, balance.STARTING_CREDITS)
        self.assertEqual(self.ben.credits, balance.STARTING_CREDITS)

    def test_landing_on_a_terminal_pays_the_fare(self):
        self.own(self.ben, self.A, self.B, self.C)
        self.game.roll()
        self.game.move(self.C)
        self.assertEqual(self.ana.credits, balance.STARTING_CREDITS - 60)
        self.assertEqual(self.ben.credits, balance.STARTING_CREDITS + 60)

    def test_rejected_rides_change_nothing(self):
        self.own(self.ben, self.B)
        self.ana.credits = 19
        with self.assertRaises(IllegalAction):
            self.game.ride(self.B)
        self.assertEqual((self.ana.credits, self.ana.position), (19, self.A))
        self.assertFalse(self.ana.bankrupt)
        with self.assertRaises(IllegalAction):
            self.game.ride(Position(1, 1))
        self.game.ride(self.C)
        with self.assertRaises(IllegalAction):
            self.game.ride(self.A)
        self.game.roll()
        with self.assertRaises(IllegalAction):
            self.game.ride(self.A)

    def test_riding_needs_a_terminal_under_the_player(self):
        self.ana.position = Position(1, 1)
        self.assertEqual(self.game.ride_destinations(), set())
        with self.assertRaises(IllegalAction):
            self.game.ride(self.B)


class DebtTest(unittest.TestCase):
    """Residential tier 1: a house sells for 60 (80% of 75) and the land gives 50."""

    def setUp(self):
        self.game = Game(["Ana", "Ben", "Eva"], Random(1), residential_board())
        self.ana, self.ben, _ = self.game.players

    def own(self, x, houses=0):
        property_ = self.game.board.property_at(Position(x, 0))
        property_.owner = self.ana
        property_.buildings = [House() for _ in range(houses)]
        return property_

    def land_on_rent(self, rent, credits):
        self.ana.credits = credits
        self.game.roll()
        target = min(self.game.board.destinations(self.ana.position, self.game.dice))
        square = self.game.board.property_at(target)
        square.owner = self.ben
        square.buildings.append(House())
        before = self.ben.credits
        with patch.object(House, "rent", rent):
            self.game.move(target)
        return self.ben.credits - before

    def test_only_what_the_debt_needs_is_sold_and_buildings_go_first(self):
        for rent, credits, houses, mortgaged, left in (
            (100, 100, 2, 0, 0),
            (100, 99, 1, 0, 59),
            (100, 40, 1, 0, 0),
            (100, 39, 0, 0, 59),
            (130, 10, 0, 0, 0),
            (131, 10, 0, 1, 49),
            (230, 10, 0, 2, 0),
        ):
            with self.subTest(rent=rent, credits=credits):
                self.setUp()
                home, land = self.own(0, houses=2), self.own(1)
                self.assertEqual(self.land_on_rent(rent, credits), rent)
                self.assertFalse(self.ana.bankrupt)
                self.assertEqual(len(home.buildings), houses)
                self.assertEqual(home.mortgaged + land.mortgaged, mortgaged)
                self.assertEqual(self.ana.credits, left)

    def test_a_player_whose_goods_fall_short_is_out_and_everything_goes_to_the_debt(self):
        home, land = self.own(0, houses=2), self.own(1)
        self.assertEqual(self.land_on_rent(231, 10), 230)
        self.assertTrue(self.ana.bankrupt)
        self.assertEqual((home.owner, land.owner), (None, None))
        self.assertFalse(home.mortgaged or land.mortgaged)

    def test_tax_can_mortgage_but_not_twice(self):
        land = self.own(0)
        self.game.round = 4
        self.ana.credits = 0
        with patch.dict(balance.PROPERTY_INCOME, {1: 0}):
            self.finish_round()
            self.assertTrue(land.mortgaged)
            self.assertEqual(self.ana.credits, 40)
            self.assertEqual(self.game.economy.tax_for(self.ana), 0)
        self.assertEqual(self.game.economy.collateral_for(self.ana), 0)

    def finish_round(self):
        round_ = self.game.round
        while self.game.round == round_:
            self.game.phase = Phase.MANAGE
            self.game.end_turn()

    def test_a_mortgaged_property_does_nothing_until_it_is_redeemed(self):
        land = self.own(0)
        squares = self.game.board.squares
        for x in (1, 2):
            squares[Position(x, 0)] = TransportTerminal(1)
            squares[Position(x, 0)].owner = self.ana
        squares[Position(3, 0)] = Service(1)
        squares[Position(3, 0)].owner = self.ana
        terminal, other, service = (squares[Position(x, 0)] for x in (1, 2, 3))
        economy = self.game.economy
        for property_ in (land, terminal, service):
            property_.mortgaged = True
        self.assertEqual(economy.rent_for(terminal), 0)
        self.assertEqual(economy.rent_for(other), 20)
        self.assertEqual(economy.income_for(self.ana), 10)
        self.assertEqual(economy.build_cost_for(self.ana, land, House), 75)
        self.game.phase = Phase.MANAGE
        for action in (
            lambda: self.game.build(land, House),
            lambda: self.game.add_perk(land, Perk.SECURITY),
            lambda: self.game.sell(land),
            lambda: self.game.redeem(other),
        ):
            with self.assertRaises(IllegalAction):
                action()
        self.ana.credits = 54
        with self.assertRaises(IllegalAction):
            self.game.redeem(land)
        self.ana.credits = 55
        self.game.redeem(land)
        self.assertEqual(self.ana.credits, 0)
        self.assertEqual(economy.income_for(self.ana), 20)


class SabotageTest(unittest.TestCase):
    def setUp(self):
        self.game = Game(["Ana", "Ben", "Eva"], Random(1), residential_board())
        self.ana, self.ben, self.eva = self.game.players
        # Residential land: a house costs 75, so repairs for four cost 150.
        self.home = self.game.board.property_at(Position(0, 0))
        self.home.owner = self.ben
        self.home.buildings = [House() for _ in range(4)]
        self.game.round = 5  # Not a tax round.
        self.game.phase = Phase.MANAGE
        self.game.sabotages_left = 3

    def test_a_player_can_do_business_between_the_roll_and_the_move(self):
        own = self.game.board.property_at(Position(1, 0))
        own.owner = self.ana
        spare = self.game.board.property_at(Position(2, 0))
        spare.owner = self.ana
        actions = (
            lambda: self.game.build(own, House),
            lambda: self.game.add_perk(own, Perk.LUXURY_FINISHES),
            lambda: self.game.sabotage(self.home, Sabotage.DAMAGE),
            lambda: self.game.sell(spare),
        )
        self.game.phase = Phase.ROLL
        for action in actions:
            with self.assertRaises(IllegalAction):
                action()
        self.game.roll()
        for action in actions:
            action()
        self.assertEqual((len(own.buildings), own.perks[Perk.LUXURY_FINISHES]), (1, 1))
        self.assertIsNone(spare.owner)
        self.assertEqual(self.game.sabotages_left, 2)
        for action in (self.game.buy, self.game.end_turn):
            with self.assertRaises(IllegalAction):
                action()
        self.game.move(min(self.game.board.destinations(self.ana.position, self.game.dice)))
        self.assertIs(self.game.phase, Phase.MANAGE)

    def pin_random(self, delay=2, catch_roll=99):
        """Saboteurs are caught when the roll is below the chance."""
        self.game.rng.randint = lambda low, high: delay if (low, high) == (2, 6) else 3
        self.game.rng.randrange = lambda sides: catch_roll

    def end_turn(self):
        self.game.end_turn()
        if self.game.phase is not Phase.GAME_OVER:
            self.game.phase = Phase.MANAGE

    def finish_round(self):
        round_ = self.game.round
        while self.game.round == round_:
            self.end_turn()

    def test_strike_waits_for_turns_of_other_players_across_rounds(self):
        # Ana orders in round 5. Her own turns do not count.
        moments = {2: (5, "Eva"), 3: (6, "Ben"), 4: (6, "Eva"), 5: (7, "Ben"), 6: (7, "Eva")}
        for delay, moment in moments.items():
            with self.subTest(delay=delay):
                self.setUp()
                self.pin_random(delay)
                self.game.sabotage(self.home, Sabotage.DAMAGE)
                while not self.game.sabotage_reports:
                    ending = self.game.round, self.game.current_player.name
                    self.end_turn()
                self.assertEqual(ending, moment)
                self.finish_round()
                self.finish_round()
                self.assertEqual(len(self.game.sabotage_reports), 1)

    def test_delay_and_limit_cover_their_whole_ranges(self):
        delays, limits = set(), set()
        for _ in range(200):
            for player in self.game.players:
                player.credits = 1000
            self.game.round = 5
            self.game.sabotage(self.home, Sabotage.DISRUPTION)
            reports, turns = len(self.game.sabotage_reports), 0
            while len(self.game.sabotage_reports) == reports:
                turns += self.game.current_player is not self.ana
                self.end_turn()
                limits.add(self.game.sabotages_left)
            delays.add(turns)
            while self.game.current_player is not self.ana:
                self.end_turn()
        self.assertEqual(delays, {2, 3, 4, 5, 6})
        self.assertEqual(limits, {1, 2, 3})

    def test_each_sabotage_in_a_turn_costs_more_up_to_the_limit(self):
        self.pin_random()
        first, step = balance.SABOTAGE_COST, balance.SABOTAGE_COST_INCREASE
        for cost in (first, first + step, first + 2 * step):
            before = self.ana.credits
            self.game.sabotage(self.home, Sabotage.DAMAGE)
            self.assertEqual(before - self.ana.credits, cost)
        before = self.ana.credits
        with self.assertRaises(IllegalAction):
            self.game.sabotage(self.home, Sabotage.DAMAGE)
        self.assertEqual(self.ana.credits, before)
        self.finish_round()
        self.assertEqual(len(self.game.sabotage_reports), 3)
        before = self.ana.credits
        self.game.sabotage(self.home, Sabotage.DAMAGE)
        self.assertEqual(before - self.ana.credits, first)

    def test_damage_costs_the_owner_repairs_reduced_by_security(self):
        self.pin_random()
        for level, repairs in enumerate((150, 75, 45, 15)):
            with self.subTest(level=level):
                self.game.round = 5
                self.home.perks[Perk.SECURITY] = level
                before = self.ben.credits
                self.game.sabotage(self.home, Sabotage.DAMAGE)
                self.assertEqual(self.ben.credits, before)
                self.finish_round()
                self.assertEqual(before + 10 - self.ben.credits, repairs)

    def test_disruption_cuts_building_revenue_for_two_rounds(self):
        self.pin_random()
        self.home.buildings = [Store(), Store(), House()]
        self.home.perks[Perk.SECURITY] = 2
        self.game.sabotage(self.home, Sabotage.DISRUPTION)
        rents, gains = [], []
        for _ in range(3):
            self.game.round = 5
            rents.append(self.home.rent())
            before = self.ben.credits
            self.finish_round()
            gains.append(self.ben.credits - before)
        # 10 from the land, and 40 from the stores of which 30% is lost.
        self.assertEqual(gains, [38, 38, 50])
        self.assertEqual(rents, [40, 28, 40])

    def test_only_caught_saboteurs_are_named_and_fined(self):
        for level, chance in enumerate(balance.CAUGHT_PERCENT):
            for roll, caught in ((chance - 1, True), (chance, False)):
                with self.subTest(level=level, roll=roll):
                    self.game.round = 5
                    self.home.perks[Perk.SECURITY] = level
                    self.pin_random(catch_roll=roll)
                    self.ana.credits = 1000
                    self.game.sabotage(self.home, Sabotage.DAMAGE)
                    self.finish_round()
                    report = self.game.sabotage_reports[-1]
                    self.assertIs(report.victim, self.ben)
                    self.assertIs(report.culprit, self.ana if caught else None)
                    fine = balance.SABOTAGE_FINE if caught else 0
                    self.assertEqual(1000 - self.ana.credits, balance.SABOTAGE_COST + fine)

    def test_selling_the_target_first_avoids_the_sabotage(self):
        self.pin_random(catch_roll=0)
        self.game.sabotage(self.home, Sabotage.DAMAGE)
        self.end_turn()
        self.game.sell(self.home)
        ben = self.ben.credits
        self.finish_round()
        self.assertEqual(self.ben.credits, ben)
        self.assertEqual(self.game.sabotage_reports, [])
        self.assertEqual(self.ana.credits, balance.STARTING_CREDITS - balance.SABOTAGE_COST)

    def test_illegal_sabotage_costs_nothing(self):
        squares = self.game.board.squares
        squares[Position(1, 0)].owner = self.ben
        squares[Position(2, 0)].owner = self.ana
        squares[Position(2, 0)].buildings.append(House())
        for x in (1, 2, 3):
            with self.subTest(x=x), self.assertRaises(IllegalAction):
                self.game.sabotage(squares[Position(x, 0)], Sabotage.DAMAGE)
        self.game.round = 3
        with self.assertRaises(IllegalAction):
            self.game.sabotage(self.home, Sabotage.DAMAGE)
        self.assertEqual(self.ana.credits, balance.STARTING_CREDITS)
        self.assertEqual(self.game.sabotages_left, 3)

    def test_a_fine_can_knock_a_player_out_but_repairs_sell_a_building(self):
        self.pin_random(catch_roll=0)
        self.ben.credits = 149
        self.ana.credits = balance.SABOTAGE_COST + balance.SABOTAGE_FINE - 1
        self.game.sabotage(self.home, Sabotage.DAMAGE)
        for _ in range(3):
            self.end_turn()
        self.assertTrue(self.ana.bankrupt)
        self.assertFalse(self.ben.bankrupt)
        self.assertEqual(len(self.home.buildings), 3)

    def test_security_has_three_paid_levels(self):
        self.home.owner = self.ana
        for _ in range(3):
            self.game.add_perk(self.home, Perk.SECURITY)
        with self.assertRaises(IllegalAction):
            self.game.add_perk(self.home, Perk.SECURITY)
        paid = balance.STARTING_CREDITS - self.ana.credits
        self.assertEqual(paid, 3 * balance.SECURITY_COST_PER_LEVEL)


class EventTest(unittest.TestCase):
    def setUp(self):
        self.game = Game(["Ana", "Ben", "Eva"], Random(1), residential_board())
        self.ana, self.ben, self.eva = self.game.players

    def own(self, player, x, buildings=0):
        property_ = self.game.board.property_at(Position(x, 0))
        property_.owner = player
        property_.buildings = [House() for _ in range(buildings)]
        return property_

    def roll_with_event(self, event, everyone=False):
        self.game._rolls_to_global_event = 1 if everyone else 10**9
        with (
            patch.object(balance, "PERSONAL_EVENT_PERCENT", 0 if everyone else 100),
            patch("game.game.draw_event", return_value=event),
        ):
            return self.game.roll()

    def finish_round(self):
        round_ = self.game.round
        while self.game.round == round_:
            self.game.phase = Phase.MANAGE
            self.game.end_turn()

    def test_personal_event_reaches_one_player_and_global_event_everyone(self):
        self.assertTrue(self.roll_with_event(BonusMoney()))
        start, bonus = balance.STARTING_CREDITS, balance.EVENT_BONUS
        self.assertEqual([p.credits for p in self.game.players], [start + bonus, start, start])
        self.assertIs(self.game.event_reports[-1].player, self.ana)
        self.game.phase = Phase.ROLL
        self.roll_with_event(BonusMoney(), everyone=True)
        self.assertEqual(
            [p.credits for p in self.game.players],
            [start + 2 * bonus, start + bonus, start + bonus],
        )
        self.assertIsNone(self.game.event_reports[-1].player)

    def test_global_events_follow_a_count_of_every_players_rolls(self):
        with patch.object(balance, "GLOBAL_EVENT_ROLLS", (4, 4)):
            game = Game(["Ana", "Ben", "Eva"], Random(1), residential_board())
            seen = []
            for _ in range(9):
                game.move(min(game.roll()))
                game.end_turn()
                seen.append(len(game.event_reports))
        self.assertEqual(seen, [0, 0, 0, 1, 1, 1, 1, 2, 2])

    def test_personal_events_happen_at_the_configured_rate(self):
        with patch.object(balance, "PERSONAL_EVENT_PERCENT", 10):
            for _ in range(5000):
                self.ana.credits = 1000
                self.game.phase = Phase.ROLL
                self.game.roll()
        self.assertTrue(400 < len(self.game.event_reports) < 600)

    def test_voucher_discounts_one_purchase_of_its_kind(self):
        home = self.own(self.ana, 0)
        for kind in Purchase:
            Voucher(kind).apply(self.ana, [], self.game.rng)
        self.game.round = 4
        self.game.phase = Phase.MANAGE
        self.game.sabotages_left = 3
        target = self.own(self.ben, 1, buildings=1)
        actions = {
            "perk": (lambda: self.game.add_perk(home, Perk.SECURITY), 42, 60),
            "building": (lambda: self.game.build(home, House), 52, 75),
            "sabotage": (lambda: self.game.sabotage(target, Sabotage.DAMAGE), 70, 150),
        }
        for name, (act, discounted, full) in actions.items():
            for cost in (discounted, full):
                with self.subTest(name=name, cost=cost):
                    before = self.ana.credits
                    act()
                    self.assertEqual(before - self.ana.credits, cost)
        self.ana.credits = 69
        with self.assertRaises(IllegalAction):
            self.game.buy()
        self.assertEqual(self.ana.vouchers[Purchase.PROPERTY], 1)
        self.ana.credits = 70
        self.game.buy()
        self.assertEqual(self.ana.credits, 0)

    def test_boost_raises_income_of_one_type_for_three_rounds(self):
        self.own(self.ana, 0)
        self.own(self.ben, 1)
        shop = self.game.board.squares[Position(2, 0)] = Commercial(1)
        shop.owner = self.ana
        IncomeBoost(Residential).apply(self.ana, [], self.game.rng)
        self.game.round = 5
        gains = []
        for _ in range(4):
            self.game.round = 5
            before = self.ana.credits, self.ben.credits
            self.finish_round()
            gains.append((self.ana.credits - before[0], self.ben.credits - before[1]))
        self.assertEqual(gains, [(25, 10)] * 3 + [(20, 10)])

    def test_higher_tax_applies_to_the_next_tax_only(self):
        self.own(self.ana, 0)
        HigherTax().apply(self.ana, [], self.game.rng)
        gains = []
        for round_ in (3, 4, 8):
            self.game.round = round_
            before = self.ana.credits
            self.finish_round()
            gains.append(self.ana.credits - before)
        # Income is 10. The tax is 10% of 100, or 15 when it is 50% higher.
        self.assertEqual(gains, [10, 10 - 15, 10 - 10])

    def test_repairs_cover_one_several_or_all_built_properties(self):
        properties = [self.own(self.ana, x, buildings=4) for x in range(5)]
        properties.append(self.own(self.ana, 5))
        for property_ in properties:
            property_.perks[Perk.SECURITY] = 3  # Security only stops saboteurs.
        # Four houses cost 300 here, so each property needs 75 of repairs.
        expected = {
            RepairScope.ONE: {75},
            RepairScope.SEVERAL: {150, 225},
            RepairScope.ALL: {375},
        }
        for scope, costs in expected.items():
            seen = {Repairs(scope).apply(self.ana, properties, self.game.rng) for _ in range(50)}
            self.assertEqual(seen, costs)

    def test_repairs_never_knock_a_player_out(self):
        for x, player in enumerate(self.game.players):
            self.own(player, x, buildings=4)
        self.ana.credits, self.ben.credits, self.eva.credits = 74, 75, 76
        options = self.roll_with_event(Repairs(RepairScope.ALL), everyone=True)
        self.assertEqual([p.credits for p in self.game.players], [0, 0, 1])
        self.assertFalse(any(p.bankrupt for p in self.game.players))
        self.assertEqual(len(self.game.board.owned_by(self.ana)), 1)
        self.game.move(min(options))
        self.assertIs(self.game.current_player, self.ana)

    def test_only_events_that_change_something_are_drawn(self):
        rng = Random(1)
        built = Residential(1)
        built.buildings.append(House())
        always = {Voucher, BonusMoney}
        for properties, types in (
            ([], always),
            ([Residential(1)], always | {IncomeBoost, HigherTax}),
            ([built], always | {IncomeBoost, HigherTax, Repairs}),
        ):
            drawn = [draw_event(rng, properties) for _ in range(3000)]
            self.assertEqual({type(event) for event in drawn}, types)
        scopes = Counter(event.scope for event in drawn if isinstance(event, Repairs))
        self.assertEqual(
            [scope for scope, _ in scopes.most_common()],
            [RepairScope.ONE, RepairScope.SEVERAL, RepairScope.ALL],
        )


if __name__ == "__main__":
    unittest.main()
