package com.stackpractices.config;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.dataformat.yaml.YAMLFactory;
import jakarta.validation.Valid;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.io.File;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class ConfigValidator {
    public static class DatabaseConfig {
        @NotBlank public String host;
        @Min(1) @Max(65535) public int port;
        @NotBlank public String username;
        @Size(min = 8) public String password;
    }

    public static class AppConfig {
        @NotBlank public String appName;
        @NotNull public String version;
        @Size(min = 2, max = 2) public String country;
        public String environment = "dev";
        public boolean debug = false;
        public List<String> allowedOrigins = new ArrayList<>();
        @Valid @NotNull public DatabaseConfig database;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("usage: ConfigValidator <fixture>");
            System.exit(64);
        }
        Path input = Path.of(args[0]);
        String name = input.getFileName().toString();
        ObjectMapper mapper = name.endsWith(".json") ? new ObjectMapper() : new ObjectMapper(new YAMLFactory());
        mapper.configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true);
        ObjectMapper json = new ObjectMapper();
        Map<String, Object> payload = new HashMap<>();
        payload.put("validator", "java-jackson-jakarta");
        payload.put("fixture", name);

        AppConfig config;
        try {
            config = mapper.readValue(new File(args[0]), AppConfig.class);
        } catch (Exception error) {
            String message = error.getMessage().replace("\n", " ");
            if (message.length() > 220) message = message.substring(0, 220) + "...";
            System.out.println("PARSE_ERROR " + error.getClass().getSimpleName() + ": " + message);
            payload.put("status", "parse-error");
            payload.put("errors", List.of(Map.of("path", "", "type", error.getClass().getSimpleName(), "message", message)));
            System.out.println("RESULT_JSON=" + json.writeValueAsString(payload));
            System.exit(2);
            return;
        }

        Validator validator = Validation.buildDefaultValidatorFactory().getValidator();
        Set<jakarta.validation.ConstraintViolation<AppConfig>> violations = validator.validate(config);
        List<Map<String, String>> errors = new ArrayList<>();
        for (jakarta.validation.ConstraintViolation<AppConfig> violation : violations) {
            errors.add(Map.of("path", violation.getPropertyPath().toString(), "type", "constraint", "message", violation.getMessage()));
        }
        if (!List.of("dev", "staging", "prod").contains(config.environment)) {
            errors.add(Map.of("path", "environment", "type", "constraint", "message", "must be one of dev, staging, prod"));
        }
        if (errors.isEmpty()) {
            System.out.println("STATUS=valid appName=" + config.appName + " port=" + config.database.port);
            payload.put("status", "valid");
            payload.put("errors", errors);
            System.out.println("RESULT_JSON=" + json.writeValueAsString(payload));
            return;
        }
        for (Map<String, String> error : errors) {
            System.out.println("ERROR path=" + error.get("path") + " msg=" + error.get("message"));
        }
        System.out.println("STATUS=invalid errors=" + errors.size());
        payload.put("status", "invalid");
        payload.put("errors", errors);
        System.out.println("RESULT_JSON=" + json.writeValueAsString(payload));
        System.exit(1);
    }
}
