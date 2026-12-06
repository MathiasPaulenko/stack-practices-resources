import java.time.Instant;
import java.util.UUID;

/**
 * JDK 26 example. java.util.UUID in older JDKs only exposes random/type-4 generation.
 */
public class UuidV7 {
    public static void main(String[] args) {
        UUID v4 = UUID.randomUUID();
        UUID v7 = UUID.ofEpochMillis(Instant.now().toEpochMilli());

        System.out.println("v4: " + v4);
        System.out.println("v7: " + v7);
        System.out.println("v7 version: " + v7.version());
    }
}
