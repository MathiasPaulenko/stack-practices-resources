import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Minimal hash-based golden-master harness for line-oriented CLI programs. */
public final class GoldenMaster {
    private GoldenMaster() {
    }

    private static String runTarget(List<String> command, String inputLine) throws IOException, InterruptedException {
        Process process = new ProcessBuilder(command).redirectErrorStream(true).start();
        process.getOutputStream().write((inputLine + "\n").getBytes(StandardCharsets.UTF_8));
        process.getOutputStream().close();
        String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        int exitCode = process.waitFor();
        if (exitCode != 0) {
            throw new IllegalStateException("target exited " + exitCode + ": " + output.strip());
        }
        return output;
    }

    private static String digest(String text) {
        try {
            MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
            byte[] bytes = sha256.digest(text.getBytes(StandardCharsets.UTF_8));
            StringBuilder result = new StringBuilder();
            for (byte value : bytes) {
                result.append(String.format("%02x", value));
            }
            return result.toString();
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(error);
        }
    }

    private static List<String> capture(List<String> command, List<String> inputs) throws IOException, InterruptedException {
        List<String> rows = new ArrayList<>();
        for (String input : inputs) {
            rows.add(digest(runTarget(command, input)) + "\t" + input);
        }
        return rows;
    }

    private static List<String> verify(List<String> command, List<String> inputs, List<String> baselineRows)
            throws IOException, InterruptedException {
        Map<String, String> expected = new LinkedHashMap<>();
        for (String row : baselineRows) {
            String[] parts = row.split("\t", 2);
            expected.put(parts[1], parts[0]);
        }

        List<String> mismatches = new ArrayList<>();
        for (String input : inputs) {
            String actual = digest(runTarget(command, input));
            if (!expected.containsKey(input)) {
                mismatches.add(input + ": missing from baseline");
            } else if (!actual.equals(expected.get(input))) {
                mismatches.add(input + ": expected " + expected.get(input) + ", got " + actual);
            }
        }
        return mismatches;
    }

    public static void main(String[] args) throws Exception {
        int separator = List.of(args).indexOf("--");
        if (args.length < 4 || separator < 0) {
            System.err.println("usage: java GoldenMaster capture|verify INPUTS BASELINE -- COMMAND [ARGS...]");
            System.exit(2);
        }

        String mode = args[0];
        Path inputsPath = Path.of(args[1]);
        Path baselinePath = Path.of(args[2]);
        List<String> command = new ArrayList<>(List.of(args).subList(separator + 1, args.length));
        List<String> inputs = Files.readAllLines(inputsPath, StandardCharsets.UTF_8);

        if (mode.equals("capture")) {
            Files.write(baselinePath, capture(command, inputs), StandardCharsets.UTF_8);
            System.out.println("captured " + inputs.size() + " cases");
            return;
        }
        if (mode.equals("verify")) {
            List<String> mismatches = verify(command, inputs, Files.readAllLines(baselinePath, StandardCharsets.UTF_8));
            if (!mismatches.isEmpty()) {
                mismatches.stream().limit(10).forEach(System.err::println);
                System.exit(1);
            }
            System.out.println("verified " + inputs.size() + " cases");
            return;
        }
        System.err.println("unknown mode: " + mode);
        System.exit(2);
    }
}
