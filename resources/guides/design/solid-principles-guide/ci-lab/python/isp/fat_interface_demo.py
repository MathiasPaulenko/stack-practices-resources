"""ISP in Python: nothing static exists to catch a fat interface.
This module imports and compiles without a single warning. The failure
only appears at runtime, and only if some caller actually invokes the
method the implementation never wanted."""

from abc import ABC, abstractmethod


class FatWorker(ABC):
    @abstractmethod
    def work(self) -> str: ...

    @abstractmethod
    def eat(self) -> str: ...

    @abstractmethod
    def attend_meeting(self) -> str: ...


class RobotWorker(FatWorker):
    def work(self) -> str:
        return "working"

    def eat(self) -> str:
        raise NotImplementedError("robots do not eat")

    def attend_meeting(self) -> str:
        raise NotImplementedError("robots do not meet")


if __name__ == "__main__":
    robot = RobotWorker()
    print(f"work() -> {robot.work()}")
    try:
        robot.eat()
    except NotImplementedError as exc:
        print(f"eat() -> {type(exc).__name__}: {exc} (only visible at runtime)")
