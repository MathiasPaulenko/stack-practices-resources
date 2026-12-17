// Negative control: the generated base cannot see hand-written subclass methods.
// This file MUST NOT compile. The harness asserts the compilation error.
public class InvalidProbe {
    public static void main(String[] args) {
        CustomerBase base = new CustomerBase(1, "Alice", "alice@example.com");
        System.out.println(base.isValidEmail());
    }
}
