import static org.assertj.core.api.SoftAssertions.assertSoftly;

import java.time.LocalDate;

import org.junit.jupiter.api.Test;

class AssertSoftlyUserTest {

    record User(long id, String email, String role, boolean active, LocalDate createdAt) {
    }

    @Test
    void should_validate_the_complete_user_response() {
        User user = new User(1, "alice@example.com", "admin", true, LocalDate.of(2026, 1, 10));

        assertSoftly(softly -> {
            softly.assertThat(user.id()).as("user id").isEqualTo(1L);
            softly.assertThat(user.email()).as("email").isEqualTo("alice@example.com");
            softly.assertThat(user.role()).as("role").isEqualTo("admin");
            softly.assertThat(user.active()).as("active flag").isTrue();
            softly.assertThat(user.createdAt()).as("creation date").isEqualTo(LocalDate.of(2026, 1, 10));
        });
    }
}
