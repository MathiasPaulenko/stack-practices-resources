package behavior;

import org.assertj.core.api.BDDSoftAssertions;
import org.assertj.core.api.junit.jupiter.SoftAssertionsExtension;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

@ExtendWith(SoftAssertionsExtension.class)
class BddExtensionScenario {

    @Test
    void bdd_soft_assertions_can_be_injected(BDDSoftAssertions softly) {
        softly.then("soft assertions").startsWith("soft");
        softly.then(42).isPositive();
    }
}
