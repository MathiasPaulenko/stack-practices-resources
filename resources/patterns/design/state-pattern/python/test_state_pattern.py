import io
import unittest
from contextlib import redirect_stdout

from state_pattern import InvalidTransition, Order


def run_quietly(action):
    with redirect_stdout(io.StringIO()):
        action()


class StatePatternTest(unittest.TestCase):
    def test_happy_path_pending_paid_shipped(self):
        order = Order()
        run_quietly(order.pay)
        self.assertEqual(order.state_name, "paid")
        run_quietly(order.ship)
        self.assertEqual(order.state_name, "shipped")

    def test_ship_before_pay_is_rejected(self):
        order = Order()
        with self.assertRaisesRegex(InvalidTransition, "ship not allowed in pending"):
            order.ship()
        self.assertEqual(order.state_name, "pending")

    def test_shipped_order_cannot_be_cancelled(self):
        order = Order()
        run_quietly(order.pay)
        run_quietly(order.ship)
        with self.assertRaisesRegex(InvalidTransition, "cancel not allowed in shipped"):
            order.cancel()
        self.assertEqual(order.state_name, "shipped")

    def test_cancelled_is_terminal(self):
        order = Order()
        run_quietly(order.cancel)
        self.assertEqual(order.state_name, "cancelled")
        for event in (order.pay, order.ship, order.cancel):
            with self.assertRaises(InvalidTransition):
                event()
        self.assertEqual(order.state_name, "cancelled")


if __name__ == "__main__":
    unittest.main()
