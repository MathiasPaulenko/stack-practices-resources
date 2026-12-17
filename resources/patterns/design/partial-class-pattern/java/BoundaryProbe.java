import java.util.Arrays;

public class BoundaryProbe {
    public static void main(String[] args) {
        Customer customer = new Customer(1, "Alice", "alice@example.com");

        System.out.println("customer.getClass(): " + customer.getClass().getSimpleName());
        System.out.println("superclass: " + customer.getClass().getSuperclass().getSimpleName());

        CustomerBase plainBase = new CustomerBase(2, "Bob", "bob@example.com");
        boolean baseHasCustomMethod = Arrays.stream(CustomerBase.class.getMethods())
            .anyMatch(m -> m.getName().equals("isValidEmail"));
        System.out.println("CustomerBase declares isValidEmail: " + baseHasCustomMethod);

        boolean subclassMethodMergedIntoBase = Arrays.stream(Customer.class.getMethods())
            .anyMatch(m -> m.getName().equals("isValidEmail") && m.getDeclaringClass() == CustomerBase.class);
        System.out.println("isValidEmail merged into the scaffolded type: " + subclassMethodMergedIntoBase);

        System.out.println("valid email via subclass: " + customer.isValidEmail());
    }
}
