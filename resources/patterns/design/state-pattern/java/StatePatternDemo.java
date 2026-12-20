/** Runnable State pattern example for an order lifecycle. */
class InvalidTransition extends RuntimeException {
    InvalidTransition(String message) {
        super(message);
    }
}

abstract class OrderState {
    final String name;

    OrderState(String name) {
        this.name = name;
    }

    void pay(Order order) {
        reject("pay");
    }

    void ship(Order order) {
        reject("ship");
    }

    void cancel(Order order) {
        reject("cancel");
    }

    void reject(String event) {
        throw new InvalidTransition(event + " not allowed in " + name);
    }
}

class PendingState extends OrderState {
    PendingState() {
        super("pending");
    }

    @Override
    void pay(Order order) {
        System.out.println("Processing payment...");
        order.transitionTo(new PaidState());
    }

    @Override
    void cancel(Order order) {
        System.out.println("Order cancelled");
        order.transitionTo(new CancelledState());
    }
}

class PaidState extends OrderState {
    PaidState() {
        super("paid");
    }

    @Override
    void ship(Order order) {
        System.out.println("Shipping order...");
        order.transitionTo(new ShippedState());
    }

    @Override
    void cancel(Order order) {
        System.out.println("Issuing refund...");
        order.transitionTo(new CancelledState());
    }
}

class ShippedState extends OrderState {
    ShippedState() {
        super("shipped");
    }
}

class CancelledState extends OrderState {
    CancelledState() {
        super("cancelled");
    }
}

class Order {
    private OrderState state = new PendingState();

    public String stateName() {
        return state.name;
    }

    void transitionTo(OrderState state) {
        this.state = state;
    }

    public void pay() {
        state.pay(this);
    }

    public void ship() {
        state.ship(this);
    }

    public void cancel() {
        state.cancel(this);
    }
}

public class StatePatternDemo {
    public static void main(String[] args) {
        Order order = new Order();
        order.pay();
        order.ship();
        try {
            order.cancel();
        } catch (InvalidTransition error) {
            System.out.println("Rejected: " + error.getMessage());
        }
    }
}
