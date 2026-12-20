package example;

public class RateLimitException extends PaymentGatewayException {
    private final long retryAfterSeconds;

    public RateLimitException(String message, int status, String responseBody, long retryAfterSeconds) {
        super(message, status, responseBody);
        this.retryAfterSeconds = retryAfterSeconds;
    }

    public long retryAfterSeconds() {
        return retryAfterSeconds;
    }
}
