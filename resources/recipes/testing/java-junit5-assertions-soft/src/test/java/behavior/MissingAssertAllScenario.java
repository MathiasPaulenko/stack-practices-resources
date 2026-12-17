package behavior;

import org.assertj.core.api.SoftAssertions;
import org.junit.jupiter.api.Test;

class MissingAssertAllScenario {

    @Test
    void missing_assertAll_leaves_failures_unreported() {
        User user = User.alice();

        SoftAssertions softly = new SoftAssertions();
        softly.assertThat(user.id()).as("user id").isEqualTo(99);
        softly.assertThat(user.role()).as("role").isEqualTo("admin");
        // no assertAll(): both failed checks disappear with the collector
    }
}
