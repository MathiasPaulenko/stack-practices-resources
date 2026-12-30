import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.Callable;
import picocli.CommandLine;
import picocli.CommandLine.Command;
import picocli.CommandLine.Option;
import picocli.CommandLine.Parameters;
import picocli.CommandLine.TypeConversionException;

@Command(
    name = "filex",
    description = "Transform and validate UTF-8 text files.",
    version = "filex 1.0.0",
    mixinStandardHelpOptions = true,
    subcommands = {FilexCli.ConvertCommand.class, FilexCli.ValidateCommand.class})
public class FilexCli implements Runnable {

    @Override
    public void run() {
        new CommandLine(this).usage(System.out);
    }

    public static void main(String[] args) {
        if (System.console() == null) {
            System.setProperty("picocli.ansi", "false");
        }
        int exitCode = new CommandLine(new FilexCli()).execute(args);
        System.exit(exitCode);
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
                // The public error below is the stable CLI contract.
            }
            throw new TypeConversionException("invalid positive integer: " + value);
        }
    }

    static String readInput(String source) throws IOException {
        if (source.equals("-")) {
            return new String(System.in.readAllBytes(), StandardCharsets.UTF_8);
        }
        try {
            return Files.readString(Path.of(source), StandardCharsets.UTF_8);
        } catch (IOException error) {
            throw new IOException("cannot read " + source + ": " + error.getMessage(), error);
        }
    }

    static int writeOutput(String target, String text) throws IOException {
        int byteCount = text.getBytes(StandardCharsets.UTF_8).length;
        if (target.equals("-")) {
            System.out.print(text);
            return byteCount;
        }
        try {
            Files.writeString(Path.of(target), text, StandardCharsets.UTF_8);
        } catch (IOException error) {
            throw new IOException("cannot write " + target + ": " + error.getMessage(), error);
        }
        return byteCount;
    }

    @Command(name = "convert", mixinStandardHelpOptions = true, description = "copy text while applying simple transformations")
    static class ConvertCommand implements Callable<Integer> {
        @Parameters(index = "0", paramLabel = "INPUT", description = "input file, or '-' for stdin")
        String input;

        @Option(
            names = {"-o", "--output"},
            paramLabel = "PATH",
            defaultValue = "-",
            description = "output file, or '-' for stdout")
        String output;

        @Option(
            names = "--count",
            paramLabel = "N",
            defaultValue = "1",
            converter = PositiveInt.class,
            description = "repeat the input N times")
        int count;

        @Option(names = "--uppercase", description = "uppercase the text")
        boolean uppercase;

        @Option(names = "--verbose", description = "write diagnostics to stderr")
        boolean verbose;

        @Override
        public Integer call() {
            String text;
            try {
                text = readInput(input);
            } catch (IOException error) {
                System.err.println("filex: error: " + error.getMessage());
                return 3;
            }

            if (uppercase) {
                text = text.toUpperCase();
            }
            String rendered = text.repeat(count);

            int byteCount;
            try {
                byteCount = writeOutput(output, rendered);
            } catch (IOException error) {
                System.err.println("filex: error: " + error.getMessage());
                return 3;
            }

            if (verbose) {
                System.err.println("read=" + input + " write=" + output + " bytes=" + byteCount);
            }
            return 0;
        }
    }

    @Command(name = "validate", mixinStandardHelpOptions = true, description = "check text shape")
    static class ValidateCommand implements Callable<Integer> {
        @Parameters(index = "0", paramLabel = "INPUT", description = "input file, or '-' for stdin")
        String input;

        @Option(names = "--strict", description = "reject trailing whitespace")
        boolean strict;

        @Override
        public Integer call() {
            String text;
            try {
                text = readInput(input);
            } catch (IOException error) {
                System.err.println("filex: error: " + error.getMessage());
                return 3;
            }

            List<String> lines = text.lines().toList();
            if (text.trim().isEmpty()) {
                System.err.println("filex: error: input is empty");
                return 3;
            }
            if (strict && lines.stream().anyMatch(line -> !line.equals(line.stripTrailing()))) {
                System.err.println("filex: error: trailing whitespace in strict mode");
                return 3;
            }

            System.out.println("valid=true lines=" + lines.size());
            return 0;
        }
    }
}
