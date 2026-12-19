import java.util.HashMap;
import java.util.Map;

/**
 * Failure-mode experiments for a small tree-walking interpreter.
 * Compile: javac FailureMatrix.java && java FailureMatrix
 */
public class FailureMatrix {

    interface Expression {
        double interpret(Map<String, Double> context);
    }

    static class NumberLiteral implements Expression {
        private final double value;

        NumberLiteral(double value) {
            this.value = value;
        }

        public double interpret(Map<String, Double> context) {
            return value;
        }
    }

    static class Variable implements Expression {
        private final String name;

        Variable(String name) {
            this.name = name;
        }

        public double interpret(Map<String, Double> context) {
            return context.getOrDefault(name, 0.0);
        }
    }

    static class StrictVariable implements Expression {
        private final String name;

        StrictVariable(String name) {
            this.name = name;
        }

        public double interpret(Map<String, Double> context) {
            if (!context.containsKey(name)) {
                throw new UnknownVariableException(name);
            }
            return context.get(name);
        }
    }

    static class Add implements Expression {
        private final Expression left;
        private final Expression right;

        Add(Expression left, Expression right) {
            this.left = left;
            this.right = right;
        }

        public double interpret(Map<String, Double> context) {
            return left.interpret(context) + right.interpret(context);
        }
    }

    static class Subtract implements Expression {
        private final Expression left;
        private final Expression right;

        Subtract(Expression left, Expression right) {
            this.left = left;
            this.right = right;
        }

        public double interpret(Map<String, Double> context) {
            return left.interpret(context) - right.interpret(context);
        }
    }

    static class Multiply implements Expression {
        private final Expression left;
        private final Expression right;

        Multiply(Expression left, Expression right) {
            this.left = left;
            this.right = right;
        }

        public double interpret(Map<String, Double> context) {
            return left.interpret(context) * right.interpret(context);
        }
    }

    static class UnknownVariableException extends RuntimeException {
        UnknownVariableException(String name) {
            super("Unknown variable: " + name);
        }
    }

    private static Expression buildLeftDeep(int depth) {
        Expression expression = new NumberLiteral(1);
        for (int index = 0; index < depth; index++) {
            expression = new Add(expression, new NumberLiteral(1));
        }
        return expression;
    }

    private static boolean succeedsAtDepth(int depth) {
        try {
            buildLeftDeep(depth).interpret(new HashMap<>());
            return true;
        } catch (StackOverflowError error) {
            return false;
        }
    }

    private static final int[] PROBE_DEPTHS = {100, 500, 1_000, 2_000, 4_000, 8_000, 16_000, 32_000};

    private static boolean[] recursionLadder() {
        boolean[] ladder = new boolean[PROBE_DEPTHS.length];
        for (int index = 0; index < PROBE_DEPTHS.length; index++) {
            ladder[index] = succeedsAtDepth(PROBE_DEPTHS[index]);
        }
        return ladder;
    }

    private static int firstFailingProbe(boolean[] ladder) {
        for (int index = 0; index < PROBE_DEPTHS.length; index++) {
            if (!ladder[index]) {
                return PROBE_DEPTHS[index];
            }
        }
        throw new IllegalStateException("no recursion failure found in probe depths");
    }

    public static void main(String[] args) {
        Map<String, Double> empty = new HashMap<>();
        System.out.println("java missing-default: " + new Variable("discount_rate").interpret(empty));

        try {
            new StrictVariable("discount_rate").interpret(empty);
        } catch (UnknownVariableException error) {
            System.out.println("java missing-strict: " + error.getMessage());
        }

        Expression checkout = new Subtract(new Variable("cart_total"), new Variable("discount_rate"));
        Map<String, Double> missingDiscount = new HashMap<>();
        missingDiscount.put("cart_total", 100.0);
        Map<String, Double> correctDiscount = new HashMap<>(missingDiscount);
        correctDiscount.put("discount_rate", 20.0);
        System.out.println("java checkout-missing-discount: charged " + checkout.interpret(missingDiscount)
            + ", correct " + checkout.interpret(correctDiscount));

        Expression wrongTree = new Multiply(
            new Add(new NumberLiteral(2), new NumberLiteral(3)),
            new NumberLiteral(4)
        );
        Expression correctTree = new Add(
            new NumberLiteral(2),
            new Multiply(new NumberLiteral(3), new NumberLiteral(4))
        );
        System.out.println("java precedence-wrong-tree: " + wrongTree.interpret(empty));
        System.out.println("java precedence-correct-tree: " + correctTree.interpret(empty));
        System.out.println("java type-mismatch: compile-time rejection (see TypeMismatchBroken.java)");
        System.out.println("java constructor-key-own-only: " + new Variable("constructor").interpret(empty));

        Map<String, Double> explicitConstructor = new HashMap<>();
        explicitConstructor.put("constructor", 7.0);
        System.out.println("java constructor-key-explicit: " + new Variable("constructor").interpret(explicitConstructor));
        boolean[] ladder = recursionLadder();
        StringBuilder renderedLadder = new StringBuilder();
        for (int index = 0; index < PROBE_DEPTHS.length; index++) {
            if (index > 0) {
                renderedLadder.append(",");
            }
            renderedLadder.append(PROBE_DEPTHS[index]).append("=").append(ladder[index] ? "ok" : "fail");
        }
        System.out.println("java recursion-depth-ladder: " + renderedLadder);
        System.out.println("java recursion-first-failing-probe: depth " + firstFailingProbe(ladder) + " (StackOverflowError)");
    }
}
