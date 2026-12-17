package behavior;

import org.assertj.core.api.SoftAssertions;
import org.junit.jupiter.api.Test;

class RecursiveComparisonScenario {

    @Test
    void recursive_comparison_failures_are_collected_through_the_soft_proxy() {
        User actual = User.alice();
        User expected = new User(1, "alice@example.com", "admin", true, actual.createdAt());

        SoftAssertions softly = new SoftAssertions();
        softly.assertThat(actual)
                .as("recursive user comparison")
                .usingRecursiveComparison()
                .isEqualTo(expected);
        softly.assertThat("after").as("assertion after recursive comparison").isEqualTo("before");
        softly.assertAll();
    }
}
