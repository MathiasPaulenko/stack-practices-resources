type NumberExpr = {
  kind: "number";
  value: number;
};

type AddExpr = {
  kind: "add";
  left: Expr;
  right: Expr;
};

type Expr = NumberExpr | AddExpr;

type VisitorObject = {
  number?: (node: NumberExpr) => void;
  add?: {
    enter?: (node: AddExpr) => void;
    exit?: (node: AddExpr) => void;
  };
};

function walk(expr: Expr, visitor: VisitorObject): void {
  if (expr.kind === "number") {
    visitor.number?.(expr);
    return;
  }

  visitor.add?.enter?.(expr);
  walk(expr.left, visitor);
  walk(expr.right, visitor);
  visitor.add?.exit?.(expr);
}

const expr: Expr = {
  kind: "add",
  left: { kind: "number", value: 2 },
  right: { kind: "number", value: 3 },
};

walk(expr, {
  number: node => console.log(`number ${node.value}`),
  add: {
    enter: () => console.log("enter add"),
    exit: () => console.log("exit add"),
  },
});

export {};
