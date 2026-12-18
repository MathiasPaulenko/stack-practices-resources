import com.fasterxml.jackson.dataformat.toml.TomlMapper;
import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;
import org.tomlj.Toml;
import org.tomlj.TomlParseResult;

public class TomlQuickstart {
    public static void main(String[] args) throws Exception {
        TomlParseResult result = Toml.parse(Path.of("fixtures/valid.toml"));
        if (result.hasErrors()) {
            result.errors().forEach(error -> System.err.println(error.toString()));
            System.exit(2);
        }

        String title = result.getString("title");
        String host = result.getString("database.host");
        long port = result.getLong("database.port");
        long servers = result.getArray("servers").size();

        System.out.println("title=" + title);
        System.out.println("database=" + host + ":" + port);
        System.out.println("servers=" + servers);

        Map<String, Object> database = new LinkedHashMap<>();
        database.put("host", host);
        database.put("port", port);
        database.put("pool_size", result.getLong("database.pool_size"));

        Map<String, Object> generated = new LinkedHashMap<>();
        generated.put("title", title);
        generated.put("debug", true);
        generated.put("database", database);

        Path target = Path.of("results/generated-java.toml");
        Files.createDirectories(target.getParent());
        new TomlMapper().writeValue(target.toFile(), generated);
        System.out.println("wrote=" + target.toString().replace(File.separatorChar, '/'));
    }
}
