package behavior;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.SoftAssertions.assertSoftly;

import org.junit.jupiter.api.Test;

class HardAssertionInsideAssertSoftlyScenario {

    @Test
    void hard_assertion_inside_the_lambda_interferes_with_collection() {
        assertSoftly(softly -> {
            softly.assertThat("soft-one").as("first soft failure").isEqualTo("soft-two");
            assertThat("hard").as("hard failure").isEqualTo("harder");
            softly.assertThat("after-hard").as("never reached").isEqualTo("unreached");
        });
    }
}
