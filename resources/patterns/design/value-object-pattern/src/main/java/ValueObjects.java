/**
 * Value Object pattern examples using Java records.
 *
 * Records give immutability and value-based equals()/hashCode() for free.
 *
 * Usage: mvn compile exec:java -Dexec.mainClass=ValueObjects
 */
public class ValueObjects {

    public record EmailAddress(String value) {
        public EmailAddress {
            if (!value.matches("^[^@]+@[^@]+\\.[^@]+$")) {
                throw new IllegalArgumentException("Invalid email: " + value);
            }
        }

        public String domain() {
            return value.substring(value.indexOf('@') + 1);
        }

        public String localPart() {
            return value.substring(0, value.indexOf('@'));
        }
    }

    // amount is integer cents, never float
    public record Money(long amount, String currency) {
        public Money {
            if (amount < 0) throw new IllegalArgumentException("Negative amount");
            if (currency == null || currency.length() != 3) {
                throw new IllegalArgumentException("Invalid currency code");
            }
        }

        public Money add(Money other) {
            if (!currency.equals(other.currency)) {
                throw new IllegalArgumentException("Currency mismatch");
            }
            return new Money(amount + other.amount, currency);
        }

        @Override
        public String toString() {
            return String.format("%s %.2f", currency, amount / 100.0);
        }
    }

    public static void main(String[] args) {
        EmailAddress email = new EmailAddress("alice@example.com");
        System.out.println(email.domain() + " " + email.localPart());

        Money price = new Money(1999, "USD");
        System.out.println(price.add(new Money(200, "USD"))); // USD 21.99

        // Equality by value: records implement equals()/hashCode() on attributes
        System.out.println(price.equals(new Money(1999, "USD"))); // true
        System.out.println(price == new Money(1999, "USD"));      // false

        try {
            new Money(-5, "USD");
        } catch (IllegalArgumentException e) {
            System.out.println("Rejected: " + e.getMessage());
        }
    }
}
