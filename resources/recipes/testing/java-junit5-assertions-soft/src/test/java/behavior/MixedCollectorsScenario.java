package behavior;

import org.assertj.core.api.SoftAssertions;
import org.junit.jupiter.api.Test;

class MixedCollectorsScenario {

    @Test
    void first_assertAll_hides_the_second_collectors_report() {
        SoftAssertions first = new SoftAssertions();
        SoftAssertions second = new SoftAssertions();

        first.assertThat("first").as("first collector").isEqualTo("first failure");
        second.assertThat("second").as("second collector").isEqualTo("second failure");

        first.assertAll();
        second.assertAll();
    }
}
