def rush_fee(total: float) -> float:
    if total >= 100:
        return 3.0
    return 1.0


if __name__ == "__main__":
    print(rush_fee(120))
