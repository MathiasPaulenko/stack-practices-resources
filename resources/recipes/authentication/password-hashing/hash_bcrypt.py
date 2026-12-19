import bcrypt

COST = 12


def hash_password(password: str) -> str:
    password_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt(rounds=COST)
    return bcrypt.hashpw(password_bytes, salt).decode("ascii")


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return bcrypt.checkpw(
            password.encode("utf-8"), stored_hash.encode("ascii")
        )
    except ValueError:
        return False


if __name__ == "__main__":
    stored = hash_password("supersecret")
    print(f"stored format: {stored[:7]}... cost={stored.split('$')[2]} salt+hash embedded")
    print(f"verify correct: {verify_password('supersecret', stored)}")
    print(f"verify wrong: {verify_password('wrong-password', stored)}")
