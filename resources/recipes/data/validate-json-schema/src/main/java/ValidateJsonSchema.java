import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Set;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.networknt.schema.JsonSchema;
import com.networknt.schema.JsonSchemaFactory;
import com.networknt.schema.SpecVersion;
import com.networknt.schema.ValidationMessage;

/**
 * Validate a JSON document against a JSON Schema with networknt.
 *
 * Usage: mvn compile exec:java -Dexec.mainClass=ValidateJsonSchema
 *        [document.json] [schema.json]
 */
public class ValidateJsonSchema {

    public static void main(String[] args) throws Exception {
        Path dataDir = Path.of("data");
        Path documentPath = args.length > 0 ? Path.of(args[0]) : dataDir.resolve("user_valid.json");
        Path schemaPath = args.length > 1 ? Path.of(args[1]) : dataDir.resolve("user_schema.json");

        ObjectMapper mapper = new ObjectMapper();
        JsonSchemaFactory factory = JsonSchemaFactory.getInstance(SpecVersion.VersionFlag.V202012);
        JsonSchema schema = factory.getSchema(Files.readString(schemaPath));
        JsonNode document = mapper.readTree(Files.readString(documentPath));

        Set<ValidationMessage> errors = schema.validate(document);
        String name = documentPath.getFileName().toString();

        if (errors.isEmpty()) {
            System.out.println(name + ": valid");
            return;
        }

        System.out.println(name + ": " + errors.size() + " error(s)");
        errors.forEach(error -> System.out.println("  - " + error.getMessage()));
        System.exit(1);
    }
}
