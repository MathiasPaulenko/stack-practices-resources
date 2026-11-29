import org.junit.jupiter.api.*;
import static org.junit.jupiter.api.Assertions.*;

/**
 * Unit tests for Calculator — JUnit 5 style.
 *
 * Run:  mvn test   (JUnit 5 on the classpath)
 */
public class CalculatorTest {
    private final Calculator calc = new Calculator();

    @Test
    void addPositiveNumbers() {
        assertEquals(5, calc.add(2, 3));
    }

    @Test
    void addNegativeNumbers() {
        assertEquals(0, calc.add(-1, 1));
    }

    @Test
    void divideCorrectly() {
        assertEquals(5.0, calc.divide(10, 2));
    }

    @Test
    void divideByZeroThrows() {
        Exception ex = assertThrows(IllegalArgumentException.class, () -> calc.divide(10, 0));
        assertEquals("Cannot divide by zero", ex.getMessage());
    }
}
