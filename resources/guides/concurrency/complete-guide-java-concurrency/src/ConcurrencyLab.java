import java.util.Map;

/**
 * Dependency-free measurement harness for the Java concurrency guide.
 *
 * Compile all sources once, then run one experiment per invocation:
 *   javac -d out src/*.java   (Unix shell)
 *   java -cp out ConcurrencyLab io --executor virtual
 */
public final class ConcurrencyLab {
    private ConcurrencyLab() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0 || "help".equals(args[0]) || "--help".equals(args[0])) {
            usage();
            return;
        }
        Map<String, String> options = LabUtil.parseOptions(args);
        switch (args[0]) {
            case "io" -> IoExperiment.run(options);
            case "pinning" -> PinningExperiment.run(options);
            case "backpressure" -> BackpressureExperiment.run(options);
            case "contention" -> ContentionExperiment.run(options);
            case "timeout" -> TimeoutExperiment.run(options);
            case "cancellation" -> CancellationContrastExperiment.run(options);
            case "deadlock" -> DeadlockExperiment.run(options);
            default -> {
                System.err.println("Unknown experiment: " + args[0]);
                usage();
                System.exit(2);
            }
        }
    }

    private static void usage() {
        System.err.println("""
                Usage: java -cp out ConcurrencyLab <experiment> [--key value]
                Experiments: io, pinning, backpressure, contention, timeout, cancellation, deadlock
                Examples:
                  java -cp out ConcurrencyLab io --executor virtual --serverLimit 0
                  java -cp out ConcurrencyLab pinning --lock synchronized --rounds 5
                  java -cp out ConcurrencyLab backpressure --mode bounded
                  java -cp out ConcurrencyLab contention --counter atomic
                """);
    }
}
