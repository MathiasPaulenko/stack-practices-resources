import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

public class CanonicalServer {
    private static final String FIRST = "id: 1\nretry: 250\ndata: hello\n\n";
    private static final String SECOND = "id: 2\nevent: notice\ndata: first line\ndata: second line\n\n";
    private static final String THIRD = ": heartbeat\nid: 3\ndata: done\n\n";

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(new InetSocketAddress("0.0.0.0", 8000), 0);
        server.setExecutor(Executors.newCachedThreadPool());
        server.createContext("/canonical", CanonicalServer::canonical);
        server.start();
    }

    static void canonical(HttpExchange exchange) {
        try {
            exchange.getResponseHeaders().set("Content-Type", "text/event-stream");
            exchange.getResponseHeaders().set("Cache-Control", "no-cache");
            exchange.getResponseHeaders().set("X-Accel-Buffering", "no");
            exchange.sendResponseHeaders(200, 0);

            write(exchange, FIRST);
            Thread.sleep(250);
            write(exchange, SECOND);
            Thread.sleep(250);
            write(exchange, THIRD);
        } catch (IOException ignored) {
            // The client disconnected.
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            exchange.close();
        }
    }

    static void write(HttpExchange exchange, String frame) throws IOException {
        OutputStream body = exchange.getResponseBody();
        body.write(frame.getBytes(StandardCharsets.UTF_8));
        body.flush();
    }
}
