import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

import org.bouncycastle.crypto.generators.Argon2BytesGenerator;
import org.bouncycastle.crypto.generators.OpenBSDBCrypt;
import org.bouncycastle.crypto.params.Argon2Parameters;

public class BenchmarkPasswords {
    private static final String PASSWORD = "supersecret-benchmark-input";
    private static final SecureRandom RANDOM = new SecureRandom();

    public static void main(String[] args) throws Exception {
        Map<String, String> options = parse(args);
        String algorithm = required(options, "algorithm");
        String profile = required(options, "profile");
        int runs = Integer.parseInt(options.getOrDefault("runs", "5"));
        int warmup = Integer.parseInt(options.getOrDefault("warmup", "1"));
        Path output = Path.of(required(options, "output"));

        for (int i = 0; i < warmup; i++) benchOnce(algorithm, profile);
        List<Double> rawSamples = new ArrayList<>();
        for (int i = 0; i < runs; i++) rawSamples.add(benchOnce(algorithm, profile));
        List<Double> samples = new ArrayList<>(rawSamples);
        Collections.sort(samples);
        double median = samples.size() % 2 == 1
                ? samples.get(samples.size() / 2)
                : (samples.get(samples.size() / 2 - 1) + samples.get(samples.size() / 2)) / 2;
        double p95 = samples.get((int) Math.round((samples.size() - 1) * 0.95));

        String parameters = parametersJson(algorithm, profile);
        String json = "{"
                + "\"language\":\"java\","
                + "\"algorithm\":\"" + algorithm + "\","
                + "\"profile\":\"" + profile + "\","
                + "\"parameters\":" + parameters + ","
                + "\"runs\":" + runs + ","
                + "\"warmup\":" + warmup + ","
                + "\"median_ms\":" + round(median) + ","
                + "\"p95_ms\":" + round(p95) + ","
                + "\"samples_ms\":" + samplesJson(rawSamples) + ","
                + "\"min_ms\":" + round(samples.get(0)) + ","
                + "\"max_ms\":" + round(samples.get(samples.size() - 1))
                + "}\n";
        Files.writeString(output, json);
    }

    private static double benchOnce(String algorithm, String profile) throws Exception {
        long start = System.nanoTime();
        switch (algorithm) {
            case "bcrypt" -> bcrypt(cost(profile));
            case "argon2id" -> argon2(profile);
            case "pbkdf2" -> pbkdf2(iterations(profile));
            default -> throw new IllegalArgumentException("unknown algorithm: " + algorithm);
        }
        return (System.nanoTime() - start) / 1_000_000.0;
    }

    private static void bcrypt(int cost) {
        byte[] salt = new byte[16];
        RANDOM.nextBytes(salt);
        OpenBSDBCrypt.generate(PASSWORD.toCharArray(), salt, cost);
    }

    private static void argon2(String profile) {
        int memory = switch (profile) {
            case "owasp-minimum" -> 19456;
            case "rfc-low-memory", "single-lane-64mib" -> 65536;
            default -> throw new IllegalArgumentException("unknown argon2 profile: " + profile);
        };
        int timeCost = profile.equals("owasp-minimum") ? 2 : 3;
        int parallelism = switch (profile) {
            case "rfc-low-memory" -> 4;
            case "owasp-minimum", "single-lane-64mib" -> 1;
            default -> throw new IllegalArgumentException("unknown argon2 profile: " + profile);
        };
        byte[] salt = new byte[16];
        RANDOM.nextBytes(salt);
        Argon2Parameters parameters = new Argon2Parameters.Builder(Argon2Parameters.ARGON2_id)
                .withSalt(salt)
                .withParallelism(parallelism)
                .withMemoryAsKB(memory)
                .withIterations(timeCost)
                .withVersion(Argon2Parameters.ARGON2_VERSION_13)
                .build();
        Argon2BytesGenerator generator = new Argon2BytesGenerator();
        generator.init(parameters);
        generator.generateBytes(PASSWORD.toCharArray(), new byte[32]);
    }

    private static void pbkdf2(int iterations) throws Exception {
        PBEKeySpec spec = new PBEKeySpec(
                PASSWORD.toCharArray(), "benchmark-fixed-salt".getBytes(), iterations, 256);
        SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).getEncoded();
    }

    private static int cost(String profile) {
        return switch (profile) {
            case "cost10" -> 10;
            case "cost12" -> 12;
            case "cost14" -> 14;
            default -> throw new IllegalArgumentException("unknown bcrypt profile: " + profile);
        };
    }

    private static int iterations(String profile) {
        return switch (profile) {
            case "210k" -> 210000;
            case "owasp-fips" -> 600000;
            case "1m" -> 1000000;
            default -> throw new IllegalArgumentException("unknown pbkdf2 profile: " + profile);
        };
    }

    private static String parametersJson(String algorithm, String profile) {
        if (algorithm.equals("bcrypt")) return "{\"cost\":" + cost(profile) + "}";
        if (algorithm.equals("pbkdf2")) return "{\"iterations\":" + iterations(profile) + "}";
        int memory = profile.equals("owasp-minimum") ? 19456 : 65536;
        int timeCost = profile.equals("owasp-minimum") ? 2 : 3;
        int parallelism = profile.equals("rfc-low-memory") ? 4 : 1;
        return "{\"memoryCost\":" + memory + ",\"timeCost\":" + timeCost + ",\"parallelism\":" + parallelism + "}";
    }

    private static String samplesJson(List<Double> samples) {
        StringBuilder output = new StringBuilder("[");
        for (int i = 0; i < samples.size(); i++) {
            if (i > 0) output.append(",");
            output.append(round(samples.get(i)));
        }
        return output.append("]").toString();
    }

    private static Map<String, String> parse(String[] args) {
        Map<String, String> options = new HashMap<>();
        for (int i = 0; i + 1 < args.length; i += 2) {
            if (args[i].startsWith("--")) options.put(args[i].substring(2), args[i + 1]);
        }
        return options;
    }

    private static String required(Map<String, String> options, String name) {
        String value = options.get(name);
        if (value == null) throw new IllegalArgumentException("missing --" + name);
        return value;
    }

    private static double round(double value) {
        return Math.round(value * 1000.0) / 1000.0;
    }
}
