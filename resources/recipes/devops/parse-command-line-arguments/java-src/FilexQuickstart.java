import java.util.concurrent.Callable;
import picocli.CommandLine;
import picocli.CommandLine.Command;
import picocli.CommandLine.Option;
import picocli.CommandLine.Parameters;
import picocli.CommandLine.TypeConversionException;

@Command(
    name = "filex",
    description = "Transform text files.",
    version = "filex 1.0.0",
    mixinStandardHelpOptions = true,
    subcommands = {FilexQuickstart.Convert.class, FilexQuickstart.Validate.class})
public class FilexQuickstart implements Runnable {

    @Override
    public void run() {
        new CommandLine(this).usage(System.out);
    }

    public static void main(String[] args) {
        if (System.console() == null) {
            System.setProperty("picocli.ansi", "false");
        }
        System.exit(new CommandLine(new FilexQuickstart()).execute(args));
    }

    static class PositiveInt implements CommandLine.ITypeConverter<Integer> {
        @Override
        public Integer convert(String value) {
            try {
                int parsed = Integer.parseInt(value);
                if (parsed >= 1) {
                    return parsed;
                }
            } catch (NumberFormatException ignored) {
                // The CLI error below is the stable contract.
            }
            throw new TypeConversionException("invalid positive integer: " + value);
        }
    }

    @Command(name = "convert", mixinStandardHelpOptions = true, description = "copy text with transformations")
    static class Convert implements Callable<Integer> {
        @Parameters(index = "0", paramLabel = "INPUT", description = "input file, or '-' for stdin")
        String input;

        @Option(names = {"-o", "--output"}, paramLabel = "PATH", defaultValue = "-", description = "output file")
        String output;

        @Option(names = "--count", paramLabel = "N", defaultValue = "1", converter = PositiveInt.class)
        int count;

        @Option(names = "--uppercase")
        boolean uppercase;

        @Option(names = "--verbose")
        boolean verbose;

        @Override
        public Integer call() {
            System.out.printf(
                "command=convert input=%s output=%s count=%d uppercase=%s verbose=%s%n",
                input, output, count, uppercase, verbose);
            return 0;
        }
    }

    @Command(name = "validate", mixinStandardHelpOptions = true, description = "check text shape")
    static class Validate implements Callable<Integer> {
        @Parameters(index = "0", paramLabel = "INPUT", description = "input file, or '-' for stdin")
        String input;

        @Option(names = "--strict")
        boolean strict;

        @Override
        public Integer call() {
            System.out.printf("command=validate input=%s strict=%s%n", input, strict);
            return 0;
        }
    }
}
