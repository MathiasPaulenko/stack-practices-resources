// Type Object Pattern: monster types as runtime data.
const fs = require('fs');
const path = require('path');

class MonsterType {
  constructor(name, baseHp, baseAttack, baseDefense, sprite, abilities) {
    this.name = name;
    this.baseHp = baseHp;
    this.baseAttack = baseAttack;
    this.baseDefense = baseDefense;
    this.sprite = sprite;
    this.abilities = abilities;
  }
}

class Monster {
  constructor(monsterType, level = 1) {
    this.monsterType = monsterType;
    this.level = level;
    this.hp = monsterType.baseHp + (level - 1) * 10;
    this.attack = monsterType.baseAttack + (level - 1) * 2;
    this.defense = monsterType.baseDefense + (level - 1) * 1;
  }

  describe() {
    return `Lv${this.level} ${this.monsterType.name} (HP:${this.hp}, ATK:${this.attack}, DEF:${this.defense})`;
  }

  useAbility(index) {
    if (index >= 0 && index < this.monsterType.abilities.length) {
      return `${this.monsterType.name} uses ${this.monsterType.abilities[index]}!`;
    }
    return 'No ability';
  }
}

class MonsterTypeRegistry {
  constructor() {
    this.types = new Map();
  }

  register(monsterType) {
    this.types.set(monsterType.name.toLowerCase(), monsterType);
  }

  get(name) {
    return this.types.get(name.toLowerCase());
  }

  loadFromJson(filePath) {
    const data = JSON.parse(fs.readFileSync(filePath, 'utf8'));
    for (const e of data.monsters) {
      this.register(new MonsterType(e.name, e.base_hp, e.base_attack, e.base_defense, e.sprite, e.abilities));
    }
  }
}

const registry = new MonsterTypeRegistry();
registry.loadFromJson(path.join(__dirname, 'monster_types.json'));

const goblin = new Monster(registry.get('goblin'), 3);
const dragon = new Monster(registry.get('dragon'), 5);
console.log(goblin.describe());
console.log(dragon.describe());
console.log(goblin.useAbility(0));
