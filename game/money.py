def change_by_percent(amount: int, percent: int) -> int:
    """Raise or lower an amount by a percentage, rounded down to whole credits."""
    return amount * (100 + percent) // 100
