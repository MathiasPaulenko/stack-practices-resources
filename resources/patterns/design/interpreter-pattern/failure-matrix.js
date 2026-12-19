// Failure-mode experiments for a small tree-walking interpreter.
// Run: node failure-matrix.js

class Expression {
  interpret(context) {
    throw new Error("Subclasses must implement interpret()");
  }
}

class NumberLiteral extends Expression {
  constructor(value) {
    super();
    this.value = value;
  }

  interpret(context) {
    return this.value;
  }
}

class Variable extends Expression {
  constructor(name) {
    super();
    this.name = name;
  }

  interpret(context) {
    return context[this.name] ?? 0;
  }
}

class StrictVariable extends Expression {
  constructor(name) {
    super();
    this.name = name;
  }

  interpret(context) {
    if (!Object.hasOwn(context, this.name)) {
      throw new Error(`Unknown variable: ${this.name}`);
    }
    return context[this.name];
  }
}

class Add extends Expression {
  constructor(left, right) {
    super();
    this.left = left;
    this.right = right;
  }

  interpret(context) {
    return this.left.interpret(context) + this.right.interpret(context);
  }
}

class Subtract extends Expression {
  constructor(left, right) {
    super();
    this.left = left;
    this.right = right;
  }

  interpret(context) {
    return this.left.interpret(context) - this.right.interpret(context);
  }
}

class Multiply extends Expression {
  constructor(left, right) {
    super();
    this.left = left;
    this.right = right;
  }

  interpret(context) {
    return this.left.interpret(context) * this.right.interpret(context);
  }
}

function buildLeftDeep(depth) {
  let expression = new NumberLiteral(1);
  for (let index = 0; index < depth; index += 1) {
    expression = new Add(expression, new NumberLiteral(1));
  }
  return expression;
}

function succeedsAtDepth(depth) {
  try {
    buildLeftDeep(depth).interpret({});
    return true;
  } catch (error) {
    if (error instanceof RangeError) {
      return false;
    }
    throw error;
  }
}

const PROBE_DEPTHS = [100, 500, 1000, 2000, 4000, 8000, 16000, 32000];

function recursionLadder() {
  return PROBE_DEPTHS.map((depth) => [depth, succeedsAtDepth(depth)]);
}

function firstFailingProbe(ladder) {
  for (const [depth, succeeded] of ladder) {
    if (!succeeded) {
      return depth;
    }
  }
  throw new Error("no recursion failure found in probe depths");
}

console.log(`javascript missing-default: ${new Variable("discount_rate").interpret({})}`);

try {
  new StrictVariable("discount_rate").interpret({});
} catch (error) {
  console.log(`javascript missing-strict: ${error.message}`);
}

const checkout = new Subtract(new Variable("cart_total"), new Variable("discount_rate"));
const charged = checkout.interpret({ cart_total: 100 });
const correct = checkout.interpret({ cart_total: 100, discount_rate: 20 });
console.log(`javascript checkout-missing-discount: charged ${charged}, correct ${correct}`);

const wrongTree = new Multiply(
  new Add(new NumberLiteral(2), new NumberLiteral(3)),
  new NumberLiteral(4)
);
const correctTree = new Add(
  new NumberLiteral(2),
  new Multiply(new NumberLiteral(3), new NumberLiteral(4))
);
console.log(`javascript precedence-wrong-tree: ${wrongTree.interpret({})}`);
console.log(`javascript precedence-correct-tree: ${correctTree.interpret({})}`);

const coerced = new Add(new NumberLiteral(2), new Variable("s")).interpret({ s: "3" });
console.log(`javascript type-mismatch: ${JSON.stringify(coerced)} (${typeof coerced})`);

const leaked = new Variable("constructor").interpret({});
console.log(`javascript constructor-key-unguarded: ${typeof leaked}`);
try {
  new StrictVariable("constructor").interpret({});
} catch (error) {
  console.log(`javascript constructor-key-guarded: ${error.message}`);
}
const ladder = recursionLadder();
const renderedLadder = ladder.map(([depth, succeeded]) => `${depth}=${succeeded ? "ok" : "fail"}`).join(",");
console.log(`javascript recursion-depth-ladder: ${renderedLadder}`);
console.log(`javascript recursion-first-failing-probe: depth ${firstFailingProbe(ladder)} (RangeError)`);
