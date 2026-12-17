package behavior;

import static org.assertj.core.api.Assertions.assertThat;

import java.lang.reflect.Method;
import java.util.List;
import java.util.Arrays;

import org.assertj.core.api.SoftAssertions;
import org.hamcrest.Matcher;
import org.junit.jupiter.api.Test;

class HamcrestOverloadAbsentScenario {

    @Test
    void soft_assertions_has_no_direct_two_argument_hamcrest_overload() {
        List<Method> directMatcherOverloads = Arrays.stream(SoftAssertions.class.getMethods())
                .filter(method -> method.getName().equals("assertThat"))
                .filter(method -> method.getParameterCount() == 2)
                .filter(method -> Matcher.class.isAssignableFrom(method.getParameterTypes()[1]))
                .toList();

        assertThat(directMatcherOverloads).isEmpty();
    }
}
