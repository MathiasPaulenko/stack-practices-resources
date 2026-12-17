package behavior;

import static org.assertj.core.api.HamcrestCondition.matching;
import static org.hamcrest.Matchers.containsString;

import org.assertj.core.api.SoftAssertions;
import org.junit.jupiter.api.Test;

class HamcrestConditionScenario {

    @Test
    void hamcrest_matchers_join_the_soft_collector_as_conditions() {
        SoftAssertions softly = new SoftAssertions();

        softly.assertThat("stackpractices").as("hamcrest condition").is(matching(containsString("missing")));
        softly.assertThat("after").as("assertion after hamcrest").isEqualTo("before");
        softly.assertAll();
    }
}
