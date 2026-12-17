package behavior;

import java.time.LocalDate;
import java.util.Objects;

import org.assertj.core.api.AbstractAssert;
import org.assertj.core.api.SoftAssertions;

record User(long id, String email, String role, boolean active, LocalDate createdAt) {
    static User alice() {
        return new User(1, "alice@example.com", "user", true, LocalDate.of(2026, 1, 10));
    }
}

class UserAssert extends AbstractAssert<UserAssert, User> {
    UserAssert(User actual) {
        super(actual, UserAssert.class);
    }

    UserAssert hasRole(String expected) {
        isNotNull();
        if (!Objects.equals(actual.role(), expected)) {
            failWithMessage("Expected role <%s> but was <%s>", expected, actual.role());
        }
        return this;
    }
}

final class UserAssertions {
    private UserAssertions() {
    }

    static UserAssert assertThat(User actual) {
        return new UserAssert(actual);
    }
}

class DomainSoftAssertions extends SoftAssertions {
    public UserAssert assertThat(User actual) {
        return proxy(UserAssert.class, User.class, actual);
    }
}
