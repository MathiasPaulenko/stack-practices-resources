package example;

import java.io.IOException;

public class PaymentGatewayException extends IOException {
    private final int status;
    private final String responseBody;

    public PaymentGatewayException(String message, int status, String responseBody) {
        this(message, status, responseBody, null);
    }

    public PaymentGatewayException(String message, int status, String responseBody, Throwable cause) {
        super(message, cause);
        this.status = status;
        this.responseBody = responseBody;
    }

    public int status() {
        return status;
    }

    public String responseBody() {
        return responseBody;
    }
}
