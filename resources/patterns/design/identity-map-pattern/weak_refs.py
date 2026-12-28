"""Identity Map with weak references — entries die with their last strong ref.

Source: https://stackpractices.com/patterns/identity-map-pattern/

Run: python weak_refs.py
Expected output: while a strong reference lives, the map returns the same
instance; once the caller drops it, the entry is collected on its own.
"""

import weakref


class User:
    def __init__(self, user_id: int, name: str):
        self.id = user_id
        self.name = name


class WeakIdentityMap:
    """WeakValueDictionary: the map holds a weak reference, not a strong one.
    The entry survives exactly as long as somebody else uses the object."""

    def __init__(self):
        self._map = weakref.WeakValueDictionary()

    def get(self, key):
        return self._map.get(key)

    def add(self, entity):
        self._map[entity.id] = entity


if __name__ == "__main__":
    imap = WeakIdentityMap()

    user = User(1, "Alice")
    imap.add(user)
    print(f"while 'user' is alive, get(1) is it   -> {imap.get(1) is user}")

    del user  # last strong reference gone — GC may collect the entry
    print(f"after 'del user', get(1)             -> {imap.get(1)}")
