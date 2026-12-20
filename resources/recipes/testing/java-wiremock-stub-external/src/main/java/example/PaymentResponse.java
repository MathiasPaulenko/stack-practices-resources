package example;

public final class PaymentResponse {
    private final int status;
    private final String body;
    private final String paymentId;
    private final String paymentStatus;

    public PaymentResponse(int status, String body, String paymentId, String paymentStatus) {
        this.status = status;
        this.body = body;
        this.paymentId = paymentId;
        this.paymentStatus = paymentStatus;
    }

    public int status() {
        return status;
    }

    public String body() {
        return body;
    }

    public String paymentId() {
        return paymentId;
    }

    public String paymentStatus() {
        return paymentStatus;
    }
}
