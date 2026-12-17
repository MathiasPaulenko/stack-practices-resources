package behavior;

import static org.assertj.core.api.SoftAssertions.assertSoftly;

import org.junit.jupiter.api.Test;

class UnexpectedExceptionInsideAssertSoftlyScenario {

    @Test
    void unexpected_exception_still_escapes_the_lambda() {
        assertSoftly(softly -> {
            softly.assertThat("soft").as("soft failure before exception").isEqualTo("other");
            throw new IllegalStateException("unexpected boom");
        });
    }
}
