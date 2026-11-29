"""Type Object Pattern: monster types as runtime data, instances referencing shared type objects."""
from dataclasses import dataclass
from typing import Dict, List
import json
import os


@dataclass(frozen=True)
class MonsterType:
    """Shared data defining a monster breed — the 'Type Object'."""
    name: str
    base_hp: int
    base_attack: int
    base_defense: int
    sprite: str
    abilities: List[str]


class Monster:
    """Individual monster instance referencing a shared MonsterType."""

    def __init__(self, monster_type: MonsterType, level: int = 1):
        self.monster_type = monster_type
        self.level = level
        self.hp = monster_type.base_hp + (level - 1) * 10
        self.attack = monster_type.base_attack + (level - 1) * 2
        self.defense = monster_type.base_defense + (level - 1) * 1

    def describe(self) -> str:
        return (f"Lv{self.level} {self.monster_type.name} "
                f"(HP:{self.hp}, ATK:{self.attack}, DEF:{self.defense})")

    def use_ability(self, index: int) -> str:
        if 0 <= index < len(self.monster_type.abilities):
            return f"{self.monster_type.name} uses {self.monster_type.abilities[index]}!"
        return "No ability"


class MonsterTypeRegistry:
    def __init__(self):
        self._types: Dict[str, MonsterType] = {}

    def register(self, monster_type: MonsterType):
        self._types[monster_type.name.lower()] = monster_type

    def get(self, name: str) -> MonsterType:
        return self._types.get(name.lower())

    def load_from_json(self, path: str):
        with open(path) as f:
            data = json.load(f)
        for entry in data["monsters"]:
            self.register(MonsterType(**entry))


if __name__ == "__main__":
    registry = MonsterTypeRegistry()
    registry.load_from_json(os.path.join(os.path.dirname(__file__), "monster_types.json"))

    goblin = Monster(registry.get("goblin"), level=3)
    dragon = Monster(registry.get("dragon"), level=5)
    print(goblin.describe())       # Lv3 Goblin (HP:50, ATK:12, DEF:6)
    print(dragon.describe())       # Lv5 Dragon (HP:240, ATK:33, DEF:19)
    print(goblin.use_ability(0))   # Goblin uses slash!
