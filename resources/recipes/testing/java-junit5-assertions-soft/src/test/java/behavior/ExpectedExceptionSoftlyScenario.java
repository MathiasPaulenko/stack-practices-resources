package behavior;

import java.io.IOException;

import org.assertj.core.api.SoftAssertions;
import org.junit.jupiter.api.Test;

class ExpectedExceptionSoftlyScenario {

    @Test
    void exception_assertion_failures_can_be_collected_softly() {
        SoftAssertions softly = new SoftAssertions();

        softly.assertThatThrownBy(() -> {
                    throw new IOException("boom");
                })
                .as("exception message")
                .hasMessage("wrong message");
        softly.assertThat("after").as("assertion after exception").isEqualTo("before");
        softly.assertAll();
    }
}
