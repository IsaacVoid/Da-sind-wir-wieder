"""What one player is allowed to see, as plain data that can be sent as JSON."""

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
from game.game import EventReport, Game, LogEntry, Phase, Sabotage, SabotageReport
from game.player import Player, Purchase
from game.properties import Perk, Property, Residential

BUILDINGS = {
    b.__name__: b
    for b in (House, Store, Factory, AdministrativeBuilding, Hotel, Mall, Megafactory)
}
LOG_LENGTH = 60


def public_rules() -> dict:
    """The numbers players may know. How often random events happen stays hidden."""
    return {
        "starting_credits": balance.STARTING_CREDITS,
        "tax_interval": Game.TAX_INTERVAL,
        "property_tax_percent": balance.TAX_PERCENT,
        "round_income": balance.ROUND_INCOME,
        "land_income": list(balance.PROPERTY_INCOME.values()),
        "land_rent_percent": balance.LAND_RENT_PERCENT,
        # A row for 0 to 4 houses and one for a hotel, with a column for each tier.
        "residential_rents": [
            *(
                [base + base * percent // 100 for base in Residential.BASE_RENTS.values()]
                for percent in Residential.HOUSES_RENT_PERCENT
            ),
            list(Property.HOTEL_RENTS.values()),
        ],
        "upgrade_percent": Property.UPGRADE_PERCENT,
        "resale_percent": balance.RESALE_PERCENT,
        "debt_sale_percent": Property.DEBT_SALE_PERCENT,
        "mortgage_percent": balance.MORTGAGE_PERCENT,
        "mortgage_interest_percent": balance.MORTGAGE_INTEREST_PERCENT,
        "land": {
            land.__name__: {
                "squares": squares,
                "prices": list(land.prices.values()),
                "build_costs": {
                    name: land(1).build_cost(building)
                    for name, building in BUILDINGS.items()
                    if building in land.build_cost_change
                },
            }
            for land, squares in Board.PROPERTY_COUNTS.items()
        },
        "buildings": {
            name: {
                "rent": building.rent,
                "income": building.income,
                "fee": building.fee,
                "rounds": building.construction_rounds,
                "size": building.size,
                "cost": building.cost,
            }
            for name, building in BUILDINGS.items()
        },
        "build_first_round": balance.BUILD_FIRST_ROUND,
        "max_buildings": balance.MAX_BUILDINGS_PER_PROPERTY,
        "administrative_tax_percent": -Economy.ADMINISTRATIVE_TAX_CHANGE,
        "service_discount_percent": -Economy.SERVICE_BUILD_COST_CHANGE,
        "terminal_fare": Economy.TERMINAL_FARE,
        "perk_costs": {perk.name: perk.cost for perk in Perk},
        "security_protection": Property.SECURITY_PROTECTION,
        "sabotage_first_round": balance.SABOTAGE_FIRST_ROUND,
        "sabotage_cost": balance.SABOTAGE_COST,
        "damage_cost": balance.SABOTAGE_COST + balance.DAMAGE_EXTRA_COST,
        "sabotage_cost_increase": balance.SABOTAGE_COST_INCREASE,
        "sabotages_per_turn": Game.SABOTAGES_PER_TURN,
        "sabotage_delay": Game.SABOTAGE_DELAY,
        "sabotage_fine": balance.SABOTAGE_FINE,
        "caught_percent": balance.CAUGHT_PERCENT,
        "repair_percent": balance.REPAIR_PERCENT,
        "disruption_rounds": balance.DISRUPTION_ROUNDS,
        "repair_rounds": balance.REPAIR_ROUNDS,
        "voucher_percent": balance.VOUCHER_PERCENT,
        "boost_percent": balance.EVENT_BOOST_PERCENT,
        "boost_rounds": balance.EVENT_BOOST_ROUNDS,
        "bonus": balance.EVENT_BONUS,
        "tax_percent": balance.EVENT_TAX_PERCENT,
        "event_repair_percent": balance.EVENT_REPAIR_PERCENT,
    }


def view_for(game: Game, viewer: Player) -> dict:
    your_turn = viewer is game.current_player and not viewer.bankrupt
    destinations = set()
    if your_turn and game.phase is Phase.MOVE:
        destinations = game.board.destinations(viewer.position, game.dice)
    visible = [
        entry
        for entry in game.log
        if not isinstance(entry, EventReport) or entry.visible_to(viewer)
    ]
    return {
        "round": game.round,
        "tax_round": game.tax_round,
        "phase": game.phase.name,
        "dice": game.dice,
        "current_player": game.players.index(game.current_player),
        "winner": game.players.index(game.winner) if game.winner else None,
        "you": game.players.index(viewer),
        "your_turn": your_turn,
        "destinations": sorted(destinations),
        "ride_destinations": sorted(game.ride_destinations()) if your_turn else [],
        "players": [
            {"name": p.name, "position": p.position, "out": p.bankrupt} for p in game.players
        ],
        "private": _private(game, viewer, your_turn),
        "squares": [
            _square(game, viewer, position, property_)
            for position, property_ in game.board.squares.items()
        ],
        # Numbered by what this player sees, so gaps cannot reveal hidden entries.
        "log": [
            {"id": number, **_log_entry(game, viewer, entry)}
            for number, entry in list(enumerate(visible))[-LOG_LENGTH:]
        ],
        "rules": public_rules(),
    }


def _private(game: Game, viewer: Player, your_turn: bool) -> dict:
    fees = [game.economy.mall_fee_for(player) for player in game.players]
    return {
        "credits": viewer.credits,
        "collateral": game.economy.collateral_for(viewer),
        "income": game.economy.income_for(viewer),
        "mall_fees_due": sum(fees) - fees[game.players.index(viewer)],
        "mall_fees_earned": fees[game.players.index(viewer)]
        * sum(p is not viewer and not p.bankrupt for p in game.players),
        "tax": game.economy.tax_for(viewer),
        "higher_tax": viewer.has_higher_tax,
        "vouchers": {p.name: count for p, count in viewer.vouchers.items() if count},
        "boosts": {t.__name__: rounds for t, rounds in viewer.boosted_rounds.items() if rounds},
        "sabotages_left": game.sabotages_left if your_turn else 0,
        "sabotage_costs": {
            kind.name: game.price_for(viewer, game.sabotage_cost_for(kind), Purchase.SABOTAGE)
            for kind in Sabotage
            if your_turn
        },
    }


def _square(game: Game, viewer: Player, position: Position, property_: Property) -> dict:
    yours = property_.owner is viewer
    square = {
        "position": position,
        "type": type(property_).__name__,
        "tier": property_.tier,
        "owner": game.players.index(property_.owner) if property_.owner else None,
        "price": game.price_for(viewer, property_.price, Purchase.PROPERTY),
        "land_income": balance.PROPERTY_INCOME[property_.tier],
        "rent": game.economy.rent_for(property_) if property_.owner else 0,
        "buildings": [type(b).__name__ for b in property_.buildings],
        # For each of the buildings above, in the same order. 0 means it is finished.
        "construction": [b.rounds_left for b in property_.buildings],
        "perks": {
            perk.name: level
            for perk, level in property_.perks.items()
            if level and (yours or perk is not Perk.SECURITY)
        },
        "disrupted_rounds": property_.disrupted_rounds,
        "mortgaged": property_.mortgaged,
    }
    if yours or property_.owner is None:
        square["build_costs"] = {
            name: game.price_for(
                viewer,
                game.economy.build_cost_for(viewer, property_, building),
                Purchase.BUILDING,
            )
            for name, building in BUILDINGS.items()
            if property_.can_build(building)
        }
    if yours:
        square["rent_once_built"] = {
            name: property_.rent_once_built(building)
            for name, building in BUILDINGS.items()
            if building.rent and property_.can_build(building)
        }
        square["perk_costs"] = {
            perk.name: game.price_for(viewer, perk.cost, Purchase.PERK)
            for perk in Perk
            if property_.can_add_perk(perk)
        }
        if property_.mortgaged:
            square["redeem_cost"] = property_.redeem_cost
        else:
            square["resale_value"] = property_.resale_value
    return square


def _log_entry(
    game: Game, viewer: Player, entry: LogEntry | SabotageReport | EventReport
) -> dict:
    def index(player: Player | None) -> int | None:
        return None if player is None else game.players.index(player)

    def position(property_: Property | None) -> Position | None:
        return next((at for at, p in game.board.squares.items() if p is property_), None)

    if isinstance(entry, SabotageReport):
        return {
            "kind": "SABOTAGE",
            "round": entry.round,
            "player": index(entry.victim),
            "position": position(entry.property),
            "detail": entry.kind.name,
            "culprit": index(entry.culprit),
            "rounds": entry.rounds,
            "repairs": entry.repairs if entry.victim is viewer else None,
        }
    if isinstance(entry, EventReport):
        return {
            "kind": "EVENT",
            "round": entry.round,
            "player": index(entry.player),
            "event": type(entry.event).__name__,
            "detail": entry.event.detail,
            "secret": entry.secret,
        }
    return {
        "kind": entry.action.name,
        "round": entry.round,
        "player": index(entry.player),
        "position": position(entry.property),
        "amount": entry.amount,
        "detail": entry.detail,
    }
