import java.io.ByteArrayOutputStream;
import java.io.PrintStream;

public class TransitionMatrix {
    public static void main(String[] args) {
        OrderState[] states = {
            new PendingState(),
            new PaidState(),
            new ShippedState(),
            new CancelledState(),
        };
        String[] events = {"pay", "ship", "cancel"};

        System.out.println("state,event,result,state_after,effect");
        for (OrderState state : states) {
            for (String event : events) {
                Order order = orderIn(state);
                ByteArrayOutputStream captured = new ByteArrayOutputStream();
                PrintStream originalOut = System.out;
                String result;
                System.setOut(new PrintStream(captured));
                try {
                    fire(order, event);
                    result = order.stateName();
                } catch (InvalidTransition error) {
                    result = "error:" + error.getMessage();
                } finally {
                    System.setOut(originalOut);
                }
                String effect = captured.toString().trim().replaceAll("\\R", " / ");
                if (effect.isEmpty()) {
                    effect = "-";
                }
                System.out.println(state.name + "," + event + "," + result + "," + order.stateName() + "," + effect);
            }
        }
    }

    static Order orderIn(OrderState state) {
        Order order = new Order();
        order.transitionTo(state);
        return order;
    }

    static void fire(Order order, String event) {
        if (event.equals("pay")) {
            order.pay();
        } else if (event.equals("ship")) {
            order.ship();
        } else {
            order.cancel();
        }
    }
}
