package behavior;

import org.assertj.core.api.SoftAssertions;
import org.assertj.core.api.junit.jupiter.InjectSoftAssertions;
import org.assertj.core.api.junit.jupiter.SoftAssertionsExtension;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

@ExtendWith(SoftAssertionsExtension.class)
class ExtensionSharedCollectorScenario {

    @InjectSoftAssertions
    private SoftAssertions fieldSoftly;

    @Test
    void field_and_parameter_injection_share_one_collector(SoftAssertions parameterSoftly) {
        fieldSoftly.assertThat("field").as("field injection").isEqualTo("field failure");
        parameterSoftly.assertThat("parameter").as("parameter injection").isEqualTo("parameter failure");
    }
}
