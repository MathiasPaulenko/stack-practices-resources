type NumberExpr = {
  kind: "number";
  value: number;
};

type AddExpr = {
  kind: "add";
  left: Expr;
  right: Expr;
};

type SubExpr = {
  kind: "sub";
  left: Expr;
  right: Expr;
};

type Expr = NumberExpr | AddExpr | SubExpr;

function assertNever(value: never): never {
  throw new Error(`Unhandled expression kind: ${JSON.stringify(value)}`);
}

function evaluate(expr: Expr): number {
  switch (expr.kind) {
    case "number":
      return expr.value;
    case "add":
      return evaluate(expr.left) + evaluate(expr.right);
    case "sub":
      return evaluate(expr.left) - evaluate(expr.right);
    default:
      return assertNever(expr);
  }
}

function printExpr(expr: Expr): string {
  switch (expr.kind) {
    case "number":
      return String(expr.value);
    case "add":
      return `(${printExpr(expr.left)} + ${printExpr(expr.right)})`;
    case "sub":
      return `(${printExpr(expr.left)} - ${printExpr(expr.right)})`;
    default:
      return assertNever(expr);
  }
}

function countNodes(expr: Expr): number {
  switch (expr.kind) {
    case "number":
      return 1;
    case "add":
      return 1 + countNodes(expr.left) + countNodes(expr.right);
    case "sub":
      return 1 + countNodes(expr.left) + countNodes(expr.right);
    default:
      return assertNever(expr);
  }
}

const expr: Expr = {
  kind: "add",
  left: { kind: "number", value: 2 },
  right: { kind: "number", value: 3 },
};

console.log(evaluate(expr));
console.log(printExpr(expr));
console.log(countNodes(expr));

export {};
