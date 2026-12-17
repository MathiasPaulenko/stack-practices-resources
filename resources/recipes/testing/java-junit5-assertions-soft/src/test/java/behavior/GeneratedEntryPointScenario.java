package behavior;

import domain.User;
import org.junit.jupiter.api.Test;

class GeneratedEntryPointScenario {

    @Test
    void generated_soft_assertions_share_the_standard_collector() {
        User user = new User(1, "alice@example.com", "user", true);

        domain.SoftAssertions softly = new domain.SoftAssertions();
        softly.assertThat(user).hasRole("admin");
        softly.assertThat(user.getEmail()).as("standard overload after generated assertion").isEqualTo("wrong@example.com");
        softly.assertAll();
    }
}
