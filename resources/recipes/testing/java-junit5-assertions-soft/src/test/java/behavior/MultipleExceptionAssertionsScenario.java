package behavior;

import java.io.IOException;

import org.assertj.core.api.SoftAssertions;
import org.junit.jupiter.api.Test;

class MultipleExceptionAssertionsScenario {

    @Test
    void multiple_exception_assertion_failures_are_all_collected() {
        SoftAssertions softly = new SoftAssertions();

        softly.assertThatExceptionOfType(IOException.class).as("first missing exception").isThrownBy(() -> {
        });
        softly.assertThatExceptionOfType(IOException.class).as("second missing exception").isThrownBy(() -> {
        });
        softly.assertAll();
    }
}
