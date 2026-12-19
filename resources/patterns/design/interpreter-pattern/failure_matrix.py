"""Failure-mode experiments for a small tree-walking interpreter.

Run: python failure_matrix.py
"""
from abc import ABC, abstractmethod


class Expression(ABC):
    @abstractmethod
    def interpret(self, context: dict):
        pass


class Number(Expression):
    def __init__(self, value):
        self.value = value

    def interpret(self, context: dict):
        return self.value


class Variable(Expression):
    def __init__(self, name: str):
        self.name = name

    def interpret(self, context: dict):
        return context.get(self.name, 0)


class StrictVariable(Expression):
    def __init__(self, name: str):
        self.name = name

    def interpret(self, context: dict):
        if self.name not in context:
            raise KeyError(self.name)
        return context[self.name]


class Add(Expression):
    def __init__(self, left: Expression, right: Expression):
        self.left = left
        self.right = right

    def interpret(self, context: dict):
        return self.left.interpret(context) + self.right.interpret(context)


class Subtract(Expression):
    def __init__(self, left: Expression, right: Expression):
        self.left = left
        self.right = right

    def interpret(self, context: dict):
        return self.left.interpret(context) - self.right.interpret(context)


class Multiply(Expression):
    def __init__(self, left: Expression, right: Expression):
        self.left = left
        self.right = right

    def interpret(self, context: dict):
        return self.left.interpret(context) * self.right.interpret(context)


def build_left_deep(depth: int) -> Expression:
    expression = Number(1)
    for _ in range(depth):
        expression = Add(expression, Number(1))
    return expression


def succeeds_at_depth(depth: int) -> bool:
    try:
        build_left_deep(depth).interpret({})
        return True
    except RecursionError:
        return False


PROBE_DEPTHS = (100, 500, 1_000, 2_000, 4_000, 8_000, 16_000, 32_000)


def recursion_ladder() -> list[tuple[int, bool]]:
    return [(depth, succeeds_at_depth(depth)) for depth in PROBE_DEPTHS]


def first_failing_probe(ladder: list[tuple[int, bool]]) -> int:
    for depth, succeeded in ladder:
        if not succeeded:
            return depth
    raise RuntimeError("no recursion failure found in probe depths")


def main() -> None:
    empty = {}
    print(f"python missing-default: {Variable('discount_rate').interpret(empty)}")

    try:
        StrictVariable("discount_rate").interpret(empty)
    except KeyError as error:
        print(f"python missing-strict: KeyError({error!s})")

    checkout = Subtract(Variable("cart_total"), Variable("discount_rate"))
    charged = checkout.interpret({"cart_total": 100})
    correct = checkout.interpret({"cart_total": 100, "discount_rate": 20})
    print(f"python checkout-missing-discount: charged {charged}, correct {correct}")

    wrong_tree = Multiply(Add(Number(2), Number(3)), Number(4))
    correct_tree = Add(Number(2), Multiply(Number(3), Number(4)))
    print(f"python precedence-wrong-tree: {wrong_tree.interpret({})}")
    print(f"python precedence-correct-tree: {correct_tree.interpret({})}")

    try:
        Add(Number(2), Variable("s")).interpret({"s": "3"})
    except TypeError as error:
        print(f"python type-mismatch: TypeError: {error}")

    print(f"python constructor-key-own-only: {Variable('constructor').interpret({})}")
    print(f"python constructor-key-explicit: {Variable('constructor').interpret({'constructor': 7})}")
    ladder = recursion_ladder()
    rendered_ladder = ",".join(f"{depth}={'ok' if succeeded else 'fail'}" for depth, succeeded in ladder)
    print(f"python recursion-depth-ladder: {rendered_ladder}")
    print(f"python recursion-first-failing-probe: depth {first_failing_probe(ladder)} (RecursionError)")


if __name__ == "__main__":
    main()
