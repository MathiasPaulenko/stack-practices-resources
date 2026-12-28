package violatingapp.domain;

import violatingapp.infra.Smtp;

/** DIP violation: the domain reaches down into infrastructure. */
public class Checkout {
    public static void checkout(String customerEmail, double total) {
        Smtp.sendEmail(customerEmail, "Order confirmed: " + total);
    }
}
