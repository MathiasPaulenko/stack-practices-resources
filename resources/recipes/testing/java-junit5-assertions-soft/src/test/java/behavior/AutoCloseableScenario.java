package behavior;

import org.assertj.core.api.AutoCloseableSoftAssertions;
import org.junit.jupiter.api.Test;

class AutoCloseableScenario {

    @Test
    void close_reports_collected_failures() {
        try (AutoCloseableSoftAssertions softly = new AutoCloseableSoftAssertions()) {
            softly.assertThat("first").as("first auto-closeable failure").isEqualTo("one");
            softly.assertThat("second").as("second auto-closeable failure").isEqualTo("two");
        }
    }
}
