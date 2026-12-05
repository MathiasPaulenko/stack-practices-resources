interface ExprVisitor<R> {
  visitNumber(node: NumberNode): R;
  visitAdd(node: AddNode): R;
  visitSub(node: SubNode): R;
}

interface Expr {
  accept<R>(visitor: ExprVisitor<R>): R;
}

class NumberNode implements Expr {
  constructor(public readonly value: number) {}

  accept<R>(visitor: ExprVisitor<R>): R {
    return visitor.visitNumber(this);
  }
}

class AddNode implements Expr {
  constructor(public readonly left: Expr, public readonly right: Expr) {}

  accept<R>(visitor: ExprVisitor<R>): R {
    return visitor.visitAdd(this);
  }
}

class SubNode implements Expr {
  constructor(public readonly left: Expr, public readonly right: Expr) {}

  accept<R>(visitor: ExprVisitor<R>): R {
    return visitor.visitSub(this);
  }
}

class EvalVisitor implements ExprVisitor<number> {
  visitNumber(node: NumberNode): number {
    return node.value;
  }

  visitAdd(node: AddNode): number {
    return node.left.accept(this) + node.right.accept(this);
  }

  visitSub(node: SubNode): number {
    return node.left.accept(this) - node.right.accept(this);
  }
}

class PrintVisitor implements ExprVisitor<string> {
  visitNumber(node: NumberNode): string {
    return String(node.value);
  }

  visitAdd(node: AddNode): string {
    return `(${node.left.accept(this)} + ${node.right.accept(this)})`;
  }

  visitSub(node: SubNode): string {
    return `(${node.left.accept(this)} - ${node.right.accept(this)})`;
  }
}

class CountNodesVisitor implements ExprVisitor<number> {
  visitNumber(): number {
    return 1;
  }

  visitAdd(node: AddNode): number {
    return 1 + node.left.accept(this) + node.right.accept(this);
  }

  visitSub(node: SubNode): number {
    return 1 + node.left.accept(this) + node.right.accept(this);
  }
}

const expr = new AddNode(new NumberNode(2), new NumberNode(3));
console.log(expr.accept(new EvalVisitor()));
console.log(expr.accept(new PrintVisitor()));
console.log(expr.accept(new CountNodesVisitor()));

export {};
