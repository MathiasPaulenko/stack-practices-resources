import java.io.ByteArrayOutputStream;
import java.io.PrintStream;

public class TransitionMatrix {
    private interface ProbeOrder {
        void pay();
        void ship();
        void cancel();
        String stateName();
    }

    public static void main(String[] args) {
        String implementation = args.length == 0 ? "class" : args[0];
        if (!implementation.equals("class") && !implementation.equals("table")) {
            throw new IllegalArgumentException("usage: java TransitionMatrix [class|table]");
        }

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
                ProbeOrder order = orderIn(implementation, state);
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

    static ProbeOrder orderIn(String implementation, OrderState state) {
        if (implementation.equals("table")) {
            TableDrivenDemo.TableOrder tableOrder = new TableDrivenDemo.TableOrder(state.name);
            return new ProbeOrder() {
                @Override
                public void pay() {
                    tableOrder.pay();
                }

                @Override
                public void ship() {
                    tableOrder.ship();
                }

                @Override
                public void cancel() {
                    tableOrder.cancel();
                }

                @Override
                public String stateName() {
                    return tableOrder.stateName();
                }
            };
        }

        Order order = new Order();
        order.transitionTo(state);
        return new ProbeOrder() {
            @Override
            public void pay() {
                order.pay();
            }

            @Override
            public void ship() {
                order.ship();
            }

            @Override
            public void cancel() {
                order.cancel();
            }

            @Override
            public String stateName() {
                return order.stateName();
            }
        };
    }

    static void fire(ProbeOrder order, String event) {
        if (event.equals("pay")) {
            order.pay();
        } else if (event.equals("ship")) {
            order.ship();
        } else {
            order.cancel();
        }
    }
}
