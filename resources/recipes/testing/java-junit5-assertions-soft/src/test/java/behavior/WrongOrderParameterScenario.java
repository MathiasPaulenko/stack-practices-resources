package behavior;

import org.assertj.core.api.SoftAssertions;
import org.assertj.core.api.junit.jupiter.SoftAssertionsExtension;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

@ExtendWith(SoftAssertionsExtension.class)
class WrongOrderParameterScenario {

    @ParameterizedTest(name = "[{index}] actual role {0}")
    @CsvSource("admin, admin")
    void soft_assertions_before_indexed_arguments_are_not_resolved(SoftAssertions softly, String actual, String expected) {
        softly.assertThat(actual).isEqualTo(expected);
    }
}
