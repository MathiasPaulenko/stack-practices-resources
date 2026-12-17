package behavior;

import org.assertj.core.api.SoftAssertions;
import org.junit.jupiter.api.Test;

class ManualAssertAllScenario {

    @Test
    void assertAll_reports_every_collected_failure() {
        User user = User.alice();

        SoftAssertions softly = new SoftAssertions();
        softly.assertThat(user.id()).as("user id").isEqualTo(99);
        softly.assertThat(user.role()).as("role").isEqualTo("admin");
        softly.assertAll();
    }
}
