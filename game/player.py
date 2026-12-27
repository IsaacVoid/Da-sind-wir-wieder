from game.board import Position


class Player:
    def __init__(self, name: str, credits: int, position: Position) -> None:
        self.name = name
        self.credits = credits
        self.position = position
        self.bankrupt = False
