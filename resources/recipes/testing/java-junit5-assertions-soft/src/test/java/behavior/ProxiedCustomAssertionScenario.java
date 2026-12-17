package behavior;

import org.junit.jupiter.api.Test;

class ProxiedCustomAssertionScenario {

    @Test
    void proxied_custom_assertion_shares_the_soft_collector() {
        User user = User.alice();

        DomainSoftAssertions softly = new DomainSoftAssertions();
        softly.assertThat(user).hasRole("admin");
        softly.assertThat(user.id()).as("standard overload").isEqualTo(99);
        softly.assertAll();
    }
}
