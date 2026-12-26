def shipping_cost(total: float, express: bool = False) -> float:
    if total < 0:
        raise ValueError("total must be positive")
    if express:
        if total >= 100:
            return 0.0
        return 12.0
    if total >= 50:
        return 0.0
    return 5.0
