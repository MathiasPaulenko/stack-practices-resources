import java.util.HashMap;
import java.util.Map;

/**
 * Intentionally invalid: verify.py compiles this file to capture javac's
 * type error for a string value in a Map<String, Double> context.
 */
public class TypeMismatchBroken {
    public static void main(String[] args) {
        Map<String, Double> context = new HashMap<>();
        context.put("s", "3");
    }
}
