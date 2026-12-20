package example;

public final class PaymentResponse {
    private final int status;
    private final String body;

    public PaymentResponse(int status, String body) {
        this.status = status;
        this.body = body;
    }

    public int status() {
        return status;
    }

    public String body() {
        return body;
    }
}
