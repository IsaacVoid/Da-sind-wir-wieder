import unittest
from collections import Counter
from random import Random
from unittest.mock import patch

from game import balance
from game.board import Board, Position
from game.buildings import (
    AdministrativeBuilding,
    Factory,
    Hotel,
    House,
    Mall,
    Megafactory,
    Store,
)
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
    Administrative,
    Commercial,
    Industrial,
    Perk,
    Residential,
    Service,
    TransportTerminal,
)


def setUpModule():
    """Keep the rules with a test of their own out of the others, and fix the tax they expect."""
    for name, value in (
        ("PERSONAL_EVENT_PERCENT", 0),
        ("GLOBAL_EVENT_ROLLS", (10**9, 10**9)),
        ("ROUND_INCOME", 0),
        ("TAX_PERCENT", 10),
        ("LAND_RENT_PERCENT", 0),
        ("BUILD_FIRST_ROUND", 1),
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
        home = Commercial(1)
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
        self.assertEqual(self.ana.credits, before[0] + 100)
        self.assertEqual(self.ben.credits, before[1] - 100)

    def test_every_type_of_property_charges_rent_for_its_land(self):
        game = Game(["Ana", "Ben"], Random(1))
        ana, ben = game.players
        with patch.object(balance, "LAND_RENT_PERCENT", 10):
            for position, property_ in game.board.squares.items():
                with self.subTest(type=type(property_).__name__, tier=property_.tier):
                    property_.owner = ben
                    game.phase, ana.position, before = Phase.MOVE, Position(9, 9), ana.credits
                    game.dice = (1, 1)
                    with patch.object(game.board, "destinations", return_value={position}):
                        game.move(position)
                    terminal = isinstance(property_, TransportTerminal)
                    rent = 20 if terminal else property_.price // 10
                    if isinstance(property_, Residential):
                        rent = {1: 40, 2: 60, 3: 80}[property_.tier]
                    self.assertEqual(before - ana.credits, rent)
                    property_.owner = None
                    ana.credits = before

    def test_land_rent_survives_a_disruption_and_luxury_raises_all_of_it(self):
        home = Commercial(3)  # Worth 340.
        home.buildings = [House(), House()]
        with patch.object(balance, "LAND_RENT_PERCENT", 10):
            self.assertEqual(home.rent(), 34 + 80)
            home.disrupt(1, 2)
            self.assertEqual(home.rent(), 34)
            home.perks[Perk.LUXURY_FINISHES] = 1
            self.assertEqual(home.rent(), 42)

    def test_residential_rent_follows_its_table(self):
        table = {
            1: (40, 100, 200, 320, 480, 1000),
            2: (60, 150, 300, 480, 720, 1500),
            3: (80, 200, 400, 640, 960, 2000),
        }
        for tier, rents in table.items():
            home = Residential(tier)
            for houses, rent in enumerate(rents[:5]):
                with self.subTest(tier=tier, houses=houses):
                    home.buildings = [House() for _ in range(houses)]
                    self.assertEqual(home.rent(), rent)
                    if houses < 4:
                        self.assertEqual(home.rent_once_built(House), rents[houses + 1])
            self.assertEqual(home.rent_once_built(Hotel), rents[5])
            home.buildings = [Hotel()]
            self.assertEqual(home.rent(), rents[5])

    def test_only_finished_houses_raise_residential_rent(self):
        home = Residential(1)
        home.buildings = [House(), House(), Store()]
        home.buildings[1].rounds_left = 1
        self.assertEqual(home.rent(), 100)
        self.assertEqual(home.rent_once_built(House), 320)
        home.disrupt(1, 2)
        self.assertEqual(home.rent(), 40)

    def test_building_waits_for_its_first_round(self):
        land = self.game.board.property_at(Position(0, 0))
        land.owner = self.ana
        self.game.phase = Phase.MANAGE
        with patch.object(balance, "BUILD_FIRST_ROUND", 6):
            self.game.round = 5
            with self.assertRaises(IllegalAction):
                self.game.build(land, House)
            self.assertEqual(self.ana.credits, balance.STARTING_CREDITS)
            self.game.round = 6
            self.game.build(land, House)
        self.assertEqual(len(land.buildings), 1)

    def test_buildings_work_after_their_construction_rounds(self):
        land = self.game.board.property_at(Position(0, 0))
        shop = self.game.board.property_at(Position(1, 0))
        land.owner = shop.owner = self.ben
        shop.buildings = [Store()]
        self.take_turn()
        self.game.end_turn()
        for building in (House, Store, Factory, AdministrativeBuilding):
            self.game.phase = Phase.MANAGE
            self.game.build(land, building)
        economy = self.game.economy

        def effects():
            return land.rent(), economy.income_for(self.ben), economy.tax_for(self.ben)

        # The land pays 10 twice and a store 20. The tax is 10% of 200 for the land and
        # 150 + 75 + 150 + 350 + 200 for the buildings, finished or not.
        expected = [
            (40, 40, 112),
            (100, 60, 112),  # House and store.
            (100, 60, 100),  # The administrative building takes 10% off the tax.
            (100, 94, 100),  # The factory pays 30 and adds 10% to two stores.
            (100, 94, 100),
        ]
        for rounds, effect in enumerate(expected):
            with self.subTest(rounds=rounds):
                self.assertIs(self.game.current_player, self.ben)
                self.assertEqual(effects(), effect)
                self.game.phase = Phase.MANAGE
                self.game.end_turn()
                self.assertEqual(effects(), effect)  # Ana's turn finishes nothing.
                self.game.phase = Phase.MANAGE
                self.game.end_turn()

    def test_four_finished_buildings_become_a_bigger_one(self):
        land = self.game.board.squares[Position(0, 0)] = Commercial(1)
        land.owner = self.ana
        self.game.phase = Phase.MANAGE
        # Four of each cost 440, 360 and 1600 on this land. The land pays 10. Each effect is
        # the rent and the income with the four, during construction, and after it.
        for basic, bigger, extra, value, effects in (
            (House, Hotel, 300, 180 + 440 + 300, [(160, 10), (120, 10), (1000, 10)]),
            (Store, Mall, 500, 180 + 360 + 500, [(0, 90), (0, 70), (0, 90)]),
            (Factory, Megafactory, 800, 180 + 1600 + 800, [(0, 130), (0, 100), (0, 210)]),
        ):
            with self.subTest(bigger=bigger.__name__):
                other = Store if basic is House else House
                for wrong in ([basic] * 3, [basic] * 3 + [other], [bigger]):
                    land.buildings = [b() for b in wrong]
                    with self.assertRaises(IllegalAction):
                        self.game.build(land, bigger)
                land.buildings = [basic() for _ in range(4)]
                land.buildings[0].rounds_left = 1
                with self.assertRaises(IllegalAction):
                    self.game.build(land, bigger)
                land.buildings[0].rounds_left = 0
                seen = [(land.rent(), self.game.economy.income_for(self.ana))]
                self.ana.credits = extra
                self.game.build(land, bigger)
                self.assertEqual(self.ana.credits, 0)
                self.assertEqual([type(b) for b in land.buildings], [bigger])
                self.assertEqual(land.value, value)
                self.assertFalse(land.can_build(House))
                self.assertEqual(land.buildings[0].rounds_left, 2)
                seen.append((land.rent(), self.game.economy.income_for(self.ana)))
                land.buildings[0].rounds_left = 0
                seen.append((land.rent(), self.game.economy.income_for(self.ana)))
                self.assertEqual(seen, effects)

    def test_land_rent_stays_whole_while_a_hotel_is_built(self):
        home = Residential(3)
        home.buildings = [Hotel()]
        home.buildings[0].rounds_left = 2
        self.assertEqual(home.rent(), 80 + 660)  # Four houses add 880.
        home.perks[Perk.SECURITY] = 1
        home.disrupt(1, 2)
        self.assertEqual(home.rent(), 80 + 132)  # 20% of 660.

    def test_a_hotel_charges_the_same_on_any_land(self):
        with patch.object(balance, "LAND_RENT_PERCENT", 10):
            for land in (Residential(2), Commercial(2), Industrial(2), Administrative(2)):
                with self.subTest(land=type(land).__name__):
                    land.buildings = [Hotel()]
                    self.assertEqual(land.rent(), 1500)

    def test_malls_and_megafactories_share_the_store_boost(self):
        shop, plant = (self.game.board.property_at(Position(x, 0)) for x in (0, 1))
        shop.owner = plant.owner = self.ana
        shop.buildings, plant.buildings = [Mall()], [Megafactory()]
        # Land 2 x 10, megafactory 200, and a mall's 80 with the 40% of four factories.
        self.assertEqual(self.game.economy.income_for(self.ana), 20 + 200 + 112)
        # A megafactory under construction counts as three factories: 80 + 30%.
        plant.buildings[0].rounds_left = 1
        self.assertEqual(self.game.economy.income_for(self.ana), 20 + 90 + 104)
        shop.buildings[0].rounds_left = 1
        self.assertEqual(self.game.economy.income_for(self.ana), 20 + 90 + 78)

    def end_round(self):
        for _ in self.game.players:
            self.game.roll()
            self.game.phase = Phase.MANAGE  # Without moving, nobody pays rent.
            self.game.end_turn()

    def test_every_rival_pays_for_malls_each_round(self):
        self.game = Game(["Ana", "Ben", "Eva"], Random(1), self.game.board)
        ana, ben, eva = self.game.players
        shop, plant = (self.game.board.property_at(Position(x, 0)) for x in (0, 1))
        shop.owner = plant.owner = ana
        shop.buildings = [Mall()]
        # Ana earns 10 from each land and 80 from the mall, before the fees.
        for change, income, fee in (
            (lambda: None, 100, 100),
            (lambda: plant.buildings.append(Factory()), 20 + 30 + 88, 110),
            # A sabotage for 2 rounds that struck one turn before this round.
            (lambda: shop.disrupt(2, 4), 20 + 30, 0),
            (lambda: None, 20 + 30 + 44, 55),
            (lambda: None, 20 + 30 + 88, 110),
        ):
            change()
            with patch.object(balance, "TAX_PERCENT", 0):
                before = [p.credits for p in (ana, ben, eva)]
                self.end_round()
            gains = [p.credits - b for p, b in zip((ana, ben, eva), before)]
            self.assertEqual(gains, [income + 2 * fee, -fee, -fee])
        shop.buildings[0].rounds_left = 3
        before = ben.credits
        self.end_round()
        self.assertEqual(ben.credits, before)

    def test_mall_fees_come_after_income_and_can_end_the_game(self):
        shop = self.game.board.property_at(Position(0, 0))
        shop.owner, shop.buildings = self.ana, [Mall()]
        for credits, out in ((0, False), (-1, True)):
            with patch.object(balance, "ROUND_INCOME", 100):
                self.ana.credits, self.ben.credits = 0, credits
                self.end_round()
            self.assertEqual(self.ben.bankrupt, out)
        self.assertEqual(self.game.phase, Phase.GAME_OVER)
        self.assertIs(self.game.winner, self.ana)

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
        self.ana.credits = 79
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
        square = self.game.board.squares[target] = Commercial(1)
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
        for kind, cost in (
            (Sabotage.DAMAGE, 150),
            (Sabotage.DISRUPTION, 150),
            (Sabotage.DAMAGE, 250),
        ):
            before = self.ana.credits
            self.game.sabotage(self.home, kind)
            self.assertEqual(before - self.ana.credits, cost)
        before = self.ana.credits
        with self.assertRaises(IllegalAction):
            self.game.sabotage(self.home, Sabotage.DAMAGE)
        self.assertEqual(self.ana.credits, before)
        self.finish_round()
        self.assertEqual(len(self.game.sabotage_reports), 3)
        before = self.ana.credits
        self.game.sabotage(self.home, Sabotage.DISRUPTION)
        self.assertEqual(before - self.ana.credits, 100)

    def test_damage_costs_the_owner_repairs_reduced_by_security(self):
        self.pin_random()
        for level, repairs in enumerate((150, 120, 90, 60)):
            with self.subTest(level=level):
                self.game.round = 5
                self.home.perks[Perk.SECURITY] = level
                before = self.ben.credits
                self.game.sabotage(self.home, Sabotage.DAMAGE)
                self.assertEqual(self.ben.credits, before)
                self.finish_round()
                self.assertEqual(before + 10 - self.ben.credits, repairs)

    def sabotage_effects(self, *kinds):
        """Ben's rent in each of the 12 turns after the strike, and his income from then on."""
        for kind in kinds:
            self.game.sabotage(self.home, kind)
        rents, gains = [], []
        while len(rents) < 12:
            self.game.round = 5  # No tax.
            before = self.ben.credits
            self.end_turn()
            if self.game.sabotage_reports:
                rents.append(self.home.rent())
                if self.ben.credits != before:
                    gains.append(self.ben.credits - before)
        return rents, gains

    def test_disruption_fades_over_its_rounds(self):
        # The house adds 60 to a rent of 40. The land pays 10 and the stores 40.
        cases = {
            (0, 1): ([40, 100, 100, 100], [10, 50, 50, 50]),
            (0, 2): ([40, 70, 100, 100], [10, 30, 50, 50]),
            (0, 3): ([40, 60, 80, 100], [10, 23, 36, 50]),
            (2, 3): ([64, 76, 88, 100], [26, 34, 42, 50]),
        }
        for (level, rounds), (rents, gains) in cases.items():
            for delay in (2, 3):  # Strikes at the end of a round, or in the middle of one.
                with self.subTest(level=level, rounds=rounds, delay=delay):
                    self.setUp()
                    self.home.buildings = [Store(), Store(), House()]
                    self.home.perks[Perk.SECURITY] = level
                    lengths = {(2, 6): delay, (1, 3): rounds}
                    self.game.rng.randint = lambda low, high: lengths[low, high]
                    self.game.rng.randrange = lambda sides: 99
                    seen_rents, seen_gains = self.sabotage_effects(Sabotage.DISRUPTION)
                    self.assertEqual(seen_rents, [r for r in rents for _ in range(3)])
                    self.assertEqual(seen_gains[:4], gains[: len(seen_gains)])
                    self.assertGreaterEqual(len(seen_gains), 3)

    def test_damage_disrupts_for_one_round_and_never_shortens_a_disruption(self):
        self.pin_random()
        self.assertEqual(self.sabotage_effects(Sabotage.DAMAGE)[0], [40] * 3 + [480] * 9)
        for kinds in ((Sabotage.DAMAGE, Sabotage.DISRUPTION), (Sabotage.DISRUPTION, Sabotage.DAMAGE)):
            self.setUp()
            self.pin_random()
            self.ben.credits = 5000
            rents, _ = self.sabotage_effects(*kinds)
            self.assertEqual(rents, [40] * 3 + [189] * 3 + [334] * 3 + [480] * 3)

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
                    self.assertEqual(1000 - self.ana.credits, 150 + fine)

    def test_selling_the_target_first_avoids_the_sabotage(self):
        self.pin_random(catch_roll=0)
        self.game.sabotage(self.home, Sabotage.DAMAGE)
        self.end_turn()
        self.game.sell(self.home)
        ben = self.ben.credits
        self.finish_round()
        self.assertEqual(self.ben.credits, ben)
        self.assertEqual(self.game.sabotage_reports, [])
        self.assertEqual(self.ana.credits, balance.STARTING_CREDITS - 150)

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
        self.ana.credits = 150 + balance.SABOTAGE_FINE - 1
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
            "sabotage": (lambda: self.game.sabotage(target, Sabotage.DAMAGE), 105, 200),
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
