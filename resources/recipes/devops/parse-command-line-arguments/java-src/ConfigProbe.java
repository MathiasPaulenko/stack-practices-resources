import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;
import java.util.concurrent.Callable;
import picocli.CommandLine;
import picocli.CommandLine.Command;
import picocli.CommandLine.Option;

@Command(name = "config-probe", mixinStandardHelpOptions = true)
public class ConfigProbe implements Callable<Integer> {
    private static final String DEFAULT_OUTPUT = "-";

    @Option(names = "--output", paramLabel = "PATH", description = "explicit output path")
    String output;

    @Option(names = "--config", paramLabel = "PATH", description = "properties file")
    String configPath;

    public static void main(String[] args) {
        if (System.console() == null) {
            System.setProperty("picocli.ansi", "false");
        }
        System.exit(new CommandLine(new ConfigProbe()).execute(args));
    }

    static Properties readProperties(String path) throws IOException {
        Properties properties = new Properties();
        if (path == null || !Files.exists(Path.of(path))) {
            return properties;
        }
        try (InputStream input = Files.newInputStream(Path.of(path))) {
            properties.load(input);
        }
        return properties;
    }

    @Override
    public Integer call() throws IOException {
        String resolvedOutput;
        String source;
        if (output != null) {
            resolvedOutput = output;
            source = "cli";
        } else {
            String envOutput = System.getenv("FILEX_OUTPUT");
            String configOutput = readProperties(configPath).getProperty("output");
            if (envOutput != null && !envOutput.isEmpty()) {
                resolvedOutput = envOutput;
                source = "env";
            } else if (configOutput != null && !configOutput.isEmpty()) {
                resolvedOutput = configOutput;
                source = "config";
            } else {
                resolvedOutput = DEFAULT_OUTPUT;
                source = "default";
            }
        }
        System.out.printf("output=%s source=%s%n", resolvedOutput, source);
        return 0;
    }
}
