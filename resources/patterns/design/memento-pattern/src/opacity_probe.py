"""Demonstrate what Python does and does not enforce for memento opacity."""


class ConventionMemento:
    def __init__(self):
        self._content = "draft"


class MangledMemento:
    def __init__(self):
        self.__content = "draft"


if __name__ == "__main__":
    convention = ConventionMemento()
    print("single underscore read:", convention._content)

    mangled = MangledMemento()
    try:
        mangled.__content
    except AttributeError as error:
        print("double underscore direct access:", type(error).__name__)

    print("double underscore mangled access:", mangled._MangledMemento__content)
