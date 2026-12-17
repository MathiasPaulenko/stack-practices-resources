package behavior;

import static org.assertj.core.api.SoftAssertions.assertSoftly;

import org.junit.jupiter.api.Test;

class AssertSoftlyFailureScenario {

    @Test
    void assertSoftly_reports_collected_failures_without_manual_assertAll() {
        assertSoftly(softly -> {
            softly.assertThat("alpha").as("first lambda failure").isEqualTo("omega");
            softly.assertThat("beta").as("second lambda failure").isEqualTo("gamma");
        });
    }
}
