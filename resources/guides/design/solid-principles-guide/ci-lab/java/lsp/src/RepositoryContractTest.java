import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

/**
 * One contract test suite, run against every implementation.
 * LSP is exactly this: substitutability verified against the contract,
 * not against the type hierarchy.
 */
public class RepositoryContractTest {
    static Stream<OrderRepository> implementations() {
        return Stream.of(new InMemoryOrderRepository(), new ReadOnlyReplicaRepository());
    }

    @ParameterizedTest
    @MethodSource("implementations")
    void savedOrderIsRetrievable(OrderRepository repo) {
        repo.save(new Order(1, "Ada", 180.0));
        assertEquals(new Order(1, "Ada", 180.0), repo.get(1));
    }

    @ParameterizedTest
    @MethodSource("implementations")
    void unknownOrderReturnsNull(OrderRepository repo) {
        assertNull(repo.get(999));
    }
}
