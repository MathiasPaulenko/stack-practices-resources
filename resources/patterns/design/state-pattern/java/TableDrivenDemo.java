import java.util.Map;

/** Table-driven variant of the order lifecycle. */
public class TableDrivenDemo {
    record Transition(String nextState, String effect) { }

    private static final Map<String, Transition> TRANSITIONS = Map.of(
        "pending:pay", new Transition("paid", "Processing payment..."),
        "pending:cancel", new Transition("cancelled", "Order cancelled"),
        "paid:ship", new Transition("shipped", "Shipping order..."),
        "paid:cancel", new Transition("cancelled", "Issuing refund...")
    );

    static class TableOrder {
        private String stateName;

        TableOrder() {
            this("pending");
        }

        TableOrder(String stateName) {
            this.stateName = stateName;
        }

        String stateName() {
            return stateName;
        }

        void fire(String event) {
            Transition transition = TRANSITIONS.get(stateName + ":" + event);
            if (transition == null) {
                throw new InvalidTransition(event + " not allowed in " + stateName);
            }
            stateName = transition.nextState();
            System.out.println(transition.effect());
        }

        void pay() {
            fire("pay");
        }

        void ship() {
            fire("ship");
        }

        void cancel() {
            fire("cancel");
        }
    }

    public static void main(String[] args) {
        TableOrder order = new TableOrder();
        order.pay();
        order.ship();
        try {
            order.cancel();
        } catch (InvalidTransition error) {
            System.out.println("Rejected: " + error.getMessage());
        }
    }
}
