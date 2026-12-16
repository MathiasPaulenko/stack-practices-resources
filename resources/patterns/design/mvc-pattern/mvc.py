class UserModel:
    def __init__(self, name: str, email: str):
        self.name = self.clean_name(name)
        self.email = email
        self._subscribers = []

    def subscribe(self, callback) -> None:
        self._subscribers.append(callback)

    def rename(self, raw_name: str) -> None:
        self.name = self.clean_name(raw_name)
        for callback in self._subscribers:
            callback(self)

    @staticmethod
    def clean_name(raw_name: str) -> str:
        cleaned = " ".join(raw_name.split())
        if not cleaned:
            raise ValueError("display name is required")
        return cleaned


class HeaderView:
    def render(self, user: UserModel) -> None:
        print(f"header: {user.name}")


class ProfileView:
    def render(self, user: UserModel) -> None:
        print(f"profile: {user.name} <{user.email}>")


class UserController:
    def __init__(self, model: UserModel):
        self.model = model

    def rename_user(self, raw_name: str) -> None:
        self.model.rename(raw_name)


if __name__ == "__main__":
    model = UserModel("Alice", "alice@example.com")
    header = HeaderView()
    profile = ProfileView()
    model.subscribe(header.render)
    model.subscribe(profile.render)

    controller = UserController(model)
    controller.rename_user("  Alicia   ")
