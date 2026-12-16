import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

public class UserMvc {
    static class UserModel {
        private String name;
        private final String email;
        private final List<Consumer<UserModel>> subscribers = new ArrayList<>();

        UserModel(String name, String email) {
            this.name = cleanName(name);
            this.email = email;
        }

        void subscribe(Consumer<UserModel> callback) {
            subscribers.add(callback);
        }

        void rename(String rawName) {
            name = cleanName(rawName);
            for (Consumer<UserModel> callback : subscribers) {
                callback.accept(this);
            }
        }

        static String cleanName(String rawName) {
            String cleaned = rawName.trim().replaceAll("\\s+", " ");
            if (cleaned.isEmpty()) {
                throw new IllegalArgumentException("display name is required");
            }
            return cleaned;
        }

        String name() {
            return name;
        }

        String email() {
            return email;
        }
    }

    static class HeaderView {
        void render(UserModel user) {
            System.out.println("header: " + user.name());
        }
    }

    static class ProfileView {
        void render(UserModel user) {
            System.out.println("profile: " + user.name() + " <" + user.email() + ">");
        }
    }

    static class UserController {
        private final UserModel model;

        UserController(UserModel model) {
            this.model = model;
        }

        void renameUser(String rawName) {
            model.rename(rawName);
        }
    }

    public static void main(String[] args) {
        UserModel model = new UserModel("Alice", "alice@example.com");
        HeaderView header = new HeaderView();
        ProfileView profile = new ProfileView();
        model.subscribe(header::render);
        model.subscribe(profile::render);

        UserController controller = new UserController(model);
        controller.renameUser("  Alicia   ");
    }
}
