import org.apache.pdfbox.Loader;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.text.PDFTextStripper;

import java.io.File;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

/**
 * Runs the corpus through Apache PDFBox and writes results/java-results.json.
 *
 * <p>Measures per fixture: whether extraction completed, the error type when
 * it did not, characters extracted, wall time, and task-specific checks
 * (reading order on the two-column paper with and without sortByPosition,
 * scan emptiness, encrypted handling with and without the password).
 *
 * <p>Run from the java/ directory: mvn -q compile exec:java
 */
public class PdfBenchmark {

    private static final String PASSWORD = "corpus-pass";
    private static final String LEFT_COLUMN_START =
            "Extraction pipelines fail in ways that are hard to predict";
    private static final String RIGHT_COLUMN_START = "the reading order survived";

    record Extraction(String status, String error, String text, double ms, int chars) {
        String toJson() {
            return "{\"status\":\"" + status + "\",\"error\":" + jsonString(error)
                    + ",\"ms\":" + ms + ",\"chars\":" + chars + "}";
        }
    }

    static String jsonString(String value) {
        if (value == null) {
            return "null";
        }
        StringBuilder out = new StringBuilder("\"");
        for (char c : value.toCharArray()) {
            switch (c) {
                case '"' -> out.append("\\\"");
                case '\\' -> out.append("\\\\");
                case '\n' -> out.append("\\n");
                case '\r' -> out.append("\\r");
                case '\t' -> out.append("\\t");
                default -> {
                    if (c < 0x20) {
                        out.append(String.format("\\u%04x", (int) c));
                    } else {
                        out.append(c);
                    }
                }
            }
        }
        return out.append('"').toString();
    }

    static Extraction extract(File file, String password, boolean sortByPosition) {
        long start = System.nanoTime();
        String text = "";
        String status = "ok";
        String error = null;
        try (PDDocument doc = password == null
                ? Loader.loadPDF(file)
                : Loader.loadPDF(file, password)) {
            PDFTextStripper stripper = new PDFTextStripper();
            stripper.setSortByPosition(sortByPosition);
            text = stripper.getText(doc);
        } catch (IOException | UncheckedIOException e) {
            status = "error";
            error = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage())
                    .replaceAll("\\s+", " ");
            if (error.length() > 90) {
                error = error.substring(0, 90);
            }
        }
        double ms = Math.round((System.nanoTime() - start) / 100_000.0) / 10.0;
        return new Extraction(status, error, text, ms, text.trim().length());
    }

    static boolean readingOrderOk(String text) {
        int left = text.indexOf(LEFT_COLUMN_START);
        int right = text.indexOf(RIGHT_COLUMN_START);
        if (left == -1) {
            return false;
        }
        if (right == -1) {
            return true;
        }
        return left < right;
    }

    public static void main(String[] args) throws IOException {
        Path corpus = Path.of("..", "corpus");
        Path results = Path.of("..", "results");
        Files.createDirectories(results);

        List<File> fixtures;
        try (Stream<Path> stream = Files.list(corpus)) {
            fixtures = stream.filter(p -> p.toString().endsWith(".pdf"))
                    .map(Path::toFile)
                    .sorted(Comparator.comparing(File::getName))
                    .toList();
        }

        StringBuilder json = new StringBuilder();
        json.append("{\"libraries\":{\"pdfbox\":\"3.0.7\",\"java\":\"")
                .append(System.getProperty("java.version").replaceAll("\\..*$", ""))
                .append("\"},\"fixtures\":{");

        List<String> entries = new ArrayList<>();
        for (File fixture : fixtures) {
            String name = fixture.getName();
            StringBuilder entry = new StringBuilder();
            entry.append(jsonString(name)).append(":{");
            entry.append("\"size_bytes\":").append(fixture.length()).append(",");

            Extraction plain = extract(fixture, null, false);
            entry.append("\"text_extraction\":{\"pdfbox\":").append(plain.toJson()).append("},");
            entry.append("\"checks\":{");

            List<String> checks = new ArrayList<>();
            switch (name) {
                case "simple-text.pdf" -> {
                    String normalized = plain.text().replaceAll("\\s+", " ");
                    checks.add("\"marker_found\":{\"pdfbox\":"
                            + normalized.contains("Total spend on replacement parts was 12,480.55") + "}");
                }
                case "two-column-paper.pdf" -> {
                    Extraction sorted = extract(fixture, null, true);
                    checks.add("\"reading_order_ok\":{\"pdfbox\":" + readingOrderOk(plain.text()) + "}");
                    checks.add("\"reading_order_sorted\":{\"pdfbox\":" + readingOrderOk(sorted.text()) + "}");
                    checks.add("\"sorted_extraction\":{\"pdfbox\":" + sorted.toJson() + "}");
                }
                case "broken-encoding-cid.pdf" -> {
                    String[] words = "Supplier statement March 2026".split(" ");
                    long hits = java.util.Arrays.stream(words)
                            .filter(plain.text()::contains).count();
                    checks.add("\"visible_text_match_ratio\":{\"pdfbox\":"
                            + (hits / (double) words.length) + "}");
                }
                case "scanned-image-only.pdf" ->
                    checks.add("\"empty_extraction\":{\"pdfbox\":" + (plain.chars() == 0) + "}");
                case "encrypted.pdf" -> {
                    Extraction withPass = extract(fixture, PASSWORD, false);
                    checks.add("\"with_password\":{\"pdfbox\":" + withPass.toJson() + "}");
                }
                default -> {
                    // No extra checks for the remaining fixtures.
                }
            }
            entry.append(String.join(",", checks));
            entry.append("}}");
            entries.add(entry.toString());
            System.out.println(name + ": pdfbox " + plain.status() + " " + plain.chars()
                    + "c/" + plain.ms() + "ms" + (plain.error() != null ? " (" + plain.error() + ")" : ""));
        }

        json.append(String.join(",", entries)).append("}}");
        Path out = results.resolve("java-results.json");
        Files.writeString(out, json.toString());
        System.out.println("wrote " + out);
    }
}
