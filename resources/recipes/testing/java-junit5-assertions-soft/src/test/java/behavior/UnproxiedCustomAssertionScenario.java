package behavior;

import static org.assertj.core.api.SoftAssertions.assertSoftly;

import org.junit.jupiter.api.Test;

class UnproxiedCustomAssertionScenario {

    @Test
    void static_custom_assertion_is_not_soft_inside_assertSoftly() {
        User user = User.alice();

        assertSoftly(softly -> {
            softly.assertThat(user.id()).as("soft id failure").isEqualTo(99);
            UserAssertions.assertThat(user).hasRole("admin");
        });
    }
}
