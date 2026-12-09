import dev.samstevens.totp.code.DefaultCodeGenerator;
import dev.samstevens.totp.exceptions.CodeGenerationException;
import dev.samstevens.totp.code.HashingAlgorithm;

import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.OptionalLong;

/**
 * Replay-aware verifier for java-totp.
 *
 * java-totp's isValidCode() returns only a boolean, so it cannot tell the
 * application which time step matched. This helper evaluates the same ±N
 * window, returns the matched time step, and leaves the atomic persistence
 * decision to SQL.
 */
public class ReplayAwareTotp {
    private final DefaultCodeGenerator generator;
    private final int periodSeconds;
    private final int discrepancySteps;

    public ReplayAwareTotp() {
        this(new DefaultCodeGenerator(HashingAlgorithm.SHA1, 6), 30, 1);
    }

    public ReplayAwareTotp(DefaultCodeGenerator generator, int periodSeconds, int discrepancySteps) {
        this.generator = generator;
        this.periodSeconds = periodSeconds;
        this.discrepancySteps = discrepancySteps;
    }

    public OptionalLong verifyAndGetTimeStep(String secret, String code, long epochSeconds)
            throws CodeGenerationException {
        long currentStep = Math.floorDiv(epochSeconds, periodSeconds);
        boolean matched = false;
        long matchedStep = Long.MIN_VALUE;

        // Evaluate every candidate in the window rather than returning at the
        // first match, matching java-totp's timing-leak avoidance approach.
        for (int i = -discrepancySteps; i <= discrepancySteps; i++) {
            long candidateStep = currentStep + i;
            String candidate = generator.generate(secret, candidateStep);
            boolean equal = constantTimeEquals(candidate, code);
            if (equal && !matched) {
                matchedStep = candidateStep;
            }
            matched = matched || equal;
        }
        return matched ? OptionalLong.of(matchedStep) : OptionalLong.empty();
    }

    /**
     * Persist the first use atomically. The database serializes concurrent
     * writers; the row-count tells whether this request won the time step.
     */
    public boolean verifySingleUse(
            Connection connection,
            long credentialId,
            String secret,
            String code,
            long epochSeconds
    ) throws SQLException, CodeGenerationException {
        OptionalLong timeStep = verifyAndGetTimeStep(secret, code, epochSeconds);
        if (timeStep.isEmpty()) {
            return false;
        }
        try (PreparedStatement statement = connection.prepareStatement(
                "UPDATE totp_credentials " +
                "SET last_timecode = ? " +
                "WHERE id = ? AND (last_timecode IS NULL OR last_timecode < ?)"
        )) {
            statement.setLong(1, timeStep.getAsLong());
            statement.setLong(2, credentialId);
            statement.setLong(3, timeStep.getAsLong());
            return statement.executeUpdate() == 1;
        }
    }

    private static boolean constantTimeEquals(String expected, String supplied) {
        byte[] a = expected.getBytes(StandardCharsets.UTF_8);
        byte[] b = supplied.getBytes(StandardCharsets.UTF_8);
        if (a.length != b.length) {
            return false;
        }
        int result = 0;
        for (int i = 0; i < a.length; i++) {
            result |= a[i] ^ b[i];
        }
        return result == 0;
    }
}
