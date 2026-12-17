package behavior;

import org.assertj.core.api.SoftAssertions;
import org.assertj.core.api.junit.jupiter.SoftAssertionsExtension;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

@ExtendWith(SoftAssertionsExtension.class)
class ParameterizedCollectorScenario {

    @ParameterizedTest(name = "[{index}] actual role {0}")
    @CsvSource({
            "admin, admin",
            "user, admin"
    })
    void each_invocation_gets_its_own_collector(String actual, String expected, SoftAssertions softly) {
        softly.assertThat(actual).as("role for invocation").isEqualTo(expected);
    }
}
