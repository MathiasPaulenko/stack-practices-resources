class UserModel:
    def __init__(self, email: str):
        cleaned = email.strip().lower()
        if "@" not in cleaned:
            raise ValueError("email must contain @")
        self.email = cleaned


def fat_controller_register(raw_email: str) -> str:
    cleaned = raw_email.strip().lower()
    if "@" not in cleaned:
        raise ValueError("email must contain @")
    return cleaned


def fat_cli_import(raw_email: str) -> str:
    cleaned = raw_email.strip()
    if "@" not in cleaned:
        raise ValueError("email must contain @")
    return cleaned


def controller_register(raw_email: str) -> str:
    return UserModel(raw_email).email


def cli_import(raw_email: str) -> str:
    return UserModel(raw_email).email


if __name__ == "__main__":
    raw = "  ALICE@EXAMPLE.COM "
    print("before web:", fat_controller_register(raw))
    print("before cli:", fat_cli_import(raw))
    print("after web:", controller_register(raw))
    print("after cli:", cli_import(raw))
