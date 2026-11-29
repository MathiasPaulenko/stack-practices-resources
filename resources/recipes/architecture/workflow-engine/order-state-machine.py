"""Order workflow as a lightweight state machine (Python + transitions).

Install: pip install transitions
Run:     python order-state-machine.py
"""
from transitions import Machine


class OrderWorkflow:
    states = ['pending', 'paid', 'shipped', 'cancelled']

    def __init__(self):
        self.machine = Machine(
            model=self,
            states=OrderWorkflow.states,
            initial='pending',
            transitions=[
                {'trigger': 'pay', 'source': 'pending', 'dest': 'paid'},
                {'trigger': 'ship', 'source': 'paid', 'dest': 'shipped'},
                {'trigger': 'cancel', 'source': ['pending', 'paid'], 'dest': 'cancelled',
                 'after': 'refund_payment'},
            ],
        )

    def refund_payment(self):
        if self.state == 'paid':
            print('Refunding payment...')


if __name__ == '__main__':
    order = OrderWorkflow()
    order.pay()
    print('after pay:', order.state)
    order.ship()
    print('after ship:', order.state)

    order2 = OrderWorkflow()
    order2.pay()
    order2.cancel()   # triggers refund_payment
    print('after cancel:', order2.state)
