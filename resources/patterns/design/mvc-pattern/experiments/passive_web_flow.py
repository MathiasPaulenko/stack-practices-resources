class UserModel:
    def __init__(self, name: str, email: str):
        self.name = name
        self.email = email

    def rename(self, raw_name: str) -> None:
        self.name = " ".join(raw_name.split())
        print(f"model.change: {self.name}")


class UserView:
    def render(self, user: UserModel) -> None:
        print(f"view.render: {user.name} <{user.email}>")


class UserController:
    def __init__(self, model: UserModel, view: UserView):
        self.model = model
        self.view = view

    def handle_post(self, raw_name: str) -> None:
        print("controller.update")
        self.model.rename(raw_name)
        print("controller.render")
        self.view.render(self.model)


if __name__ == "__main__":
    model = UserModel("Alice", "alice@example.com")
    view = UserView()
    controller = UserController(model, view)
    controller.handle_post("  Alicia   ")
