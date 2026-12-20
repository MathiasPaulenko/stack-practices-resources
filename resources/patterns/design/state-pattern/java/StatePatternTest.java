import java.io.ByteArrayOutputStream;
import java.io.PrintStream;

public class StatePatternTest {
    public static void main(String[] args) {
        happyPathReachesShipped();
        shipBeforePayIsRejected();
        shippedOrderCannotBeCancelled();
        cancelledIsTerminal();
        System.out.println("4 tests passed");
    }

    static void happyPathReachesShipped() {
        Order order = new Order();
        quietly(order::pay);
        assertEquals("paid", order.stateName());
        quietly(order::ship);
        assertEquals("shipped", order.stateName());
    }

    static void shipBeforePayIsRejected() {
        Order order = new Order();
        expectInvalid(order::ship, "ship not allowed in pending");
        assertEquals("pending", order.stateName());
    }

    static void shippedOrderCannotBeCancelled() {
        Order order = new Order();
        quietly(order::pay);
        quietly(order::ship);
        expectInvalid(order::cancel, "cancel not allowed in shipped");
        assertEquals("shipped", order.stateName());
    }

    static void cancelledIsTerminal() {
        Order order = new Order();
        quietly(order::cancel);
        assertEquals("cancelled", order.stateName());
        expectInvalid(order::pay, "pay not allowed in cancelled");
        expectInvalid(order::ship, "ship not allowed in cancelled");
        expectInvalid(order::cancel, "cancel not allowed in cancelled");
        assertEquals("cancelled", order.stateName());
    }

    static void quietly(Runnable action) {
        PrintStream originalOut = System.out;
        System.setOut(new PrintStream(new ByteArrayOutputStream()));
        try {
            action.run();
        } finally {
            System.setOut(originalOut);
        }
    }

    static void expectInvalid(Runnable action, String expectedMessage) {
        try {
            action.run();
            throw new AssertionError("Expected InvalidTransition: " + expectedMessage);
        } catch (InvalidTransition error) {
            assertEquals(expectedMessage, error.getMessage());
        }
    }

    static void assertEquals(String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError("Expected " + expected + " but got " + actual);
        }
    }
}
