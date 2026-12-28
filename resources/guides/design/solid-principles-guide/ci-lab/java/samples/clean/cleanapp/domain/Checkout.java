package cleanapp.domain;

import cleanapp.ports.Notifier;

/** Clean: the domain depends only on the abstraction. */
public class Checkout {
    public static void checkout(Notifier notifier, String customerEmail, double total) {
        notifier.sendConfirmation(customerEmail, total);
    }
}
