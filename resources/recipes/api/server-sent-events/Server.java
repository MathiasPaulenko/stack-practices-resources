import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Executors;

public class Server {
    private static final String FIRST = "id: 1\nretry: 250\ndata: hello\n\n";
    private static final String SECOND = "id: 2\nevent: notice\ndata: first line\ndata: second line\n\n";
    private static final String THIRD = ": heartbeat\nid: 3\ndata: done\n\n";

    private static final byte[] EDGE_BYTES = (
        "foo: ignored\n" +
        "id: 7\n" +
        "data: kept\n\n" +
        "retry: nope\n" +
        "data: retry unchanged\n\n" +
        "id: bad\0id\n" +
        "data: id ignored\n\n" +
        "data: trailing incomplete"
    ).getBytes(StandardCharsets.UTF_8);

    private static final Map<Integer, String> REPLAY_EVENTS = Map.of(
        1, "id: 1\nretry: 250\ndata: replay one\n\n",
        2, "id: 2\ndata: replay two\n\n",
        3, "id: 3\ndata: replay three\n\n",
        4, "id: 4\ndata: replay four\n\n"
    );
    private static final List<String> REPLAY_REQUESTS = Collections.synchronizedList(new ArrayList<>());

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(new InetSocketAddress("0.0.0.0", 8000), 0);
        server.setExecutor(Executors.newCachedThreadPool());
        server.createContext("/", Server::client);
        server.createContext("/healthz", Server::healthz);
        server.createContext("/debug/replay-requests", Server::replayRequests);
        server.createContext("/canonical", Server::canonical);
        server.createContext("/edge", Server::edge);
        server.createContext("/replay", Server::replay);
        server.start();
        System.out.println("SSE contract server on http://localhost:8000");
    }

    private static void sseHeaders(HttpExchange exchange) throws IOException {
        exchange.getResponseHeaders().set("Content-Type", "text/event-stream");
        exchange.getResponseHeaders().set("Cache-Control", "no-cache");
        exchange.getResponseHeaders().set("X-Accel-Buffering", "no");
        exchange.sendResponseHeaders(200, 0);
    }

    private static void write(HttpExchange exchange, String frame) throws IOException {
        OutputStream body = exchange.getResponseBody();
        body.write(frame.getBytes(StandardCharsets.UTF_8));
        body.flush();
    }

    private static void client(HttpExchange exchange) throws IOException {
        if (!exchange.getRequestURI().getPath().equals("/")) {
            exchange.sendResponseHeaders(404, -1);
            exchange.close();
            return;
        }
        byte[] html = Files.readAllBytes(Path.of("client.html"));
        exchange.getResponseHeaders().set("Content-Type", "text/html; charset=utf-8");
        exchange.sendResponseHeaders(200, html.length);
        exchange.getResponseBody().write(html);
        exchange.close();
    }

    private static void healthz(HttpExchange exchange) throws IOException {
        String json = "{\"backend\":\"java\",\"runtime\":\"Java " +
            System.getProperty("java.version") + "\",\"framework\":\"JDK HttpServer\"}";
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "application/json");
        exchange.sendResponseHeaders(200, bytes.length);
        exchange.getResponseBody().write(bytes);
        exchange.close();
    }

    private static void replayRequests(HttpExchange exchange) throws IOException {
        StringBuilder json = new StringBuilder("[");
        synchronized (REPLAY_REQUESTS) {
            int from = Math.max(0, REPLAY_REQUESTS.size() - 20);
            for (int i = from; i < REPLAY_REQUESTS.size(); i++) {
                if (json.length() > 1) json.append(',');
                String value = REPLAY_REQUESTS.get(i);
                json.append("{\"lastEventId\":");
                json.append(value == null ? "null" : "\"" + value + "\"");
                json.append('}');
            }
        }
        json.append(']');
        byte[] bytes = json.toString().getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "application/json");
        exchange.sendResponseHeaders(200, bytes.length);
        exchange.getResponseBody().write(bytes);
        exchange.close();
    }

    private static void canonical(HttpExchange exchange) {
        try (exchange) {
            sseHeaders(exchange);
            write(exchange, FIRST);
            Thread.sleep(250);
            write(exchange, SECOND);
            Thread.sleep(250);
            write(exchange, THIRD);
        } catch (IOException ignored) {
            // The client disconnected while the stream was open.
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    private static void edge(HttpExchange exchange) throws IOException {
        sseHeaders(exchange);
        exchange.getResponseBody().write(EDGE_BYTES);
        exchange.close();
    }

    private static void replay(HttpExchange exchange) {
        try (exchange) {
            sseHeaders(exchange);
            String lastEventId = exchange.getRequestHeaders().getFirst("Last-Event-ID");
            REPLAY_REQUESTS.add(lastEventId);

            if (lastEventId == null) {
                write(exchange, REPLAY_EVENTS.get(1));
                write(exchange, REPLAY_EVENTS.get(2));
                return;
            }

            int lastId;
            try {
                lastId = Integer.parseInt(lastEventId);
            } catch (NumberFormatException e) {
                write(exchange, "event: reset\ndata: outside replay window\n\n");
                return;
            }

            if (lastId < 0 || lastId > 4) {
                write(exchange, "event: reset\ndata: outside replay window\n\n");
                return;
            }

            for (int eventId = 1; eventId <= 4; eventId++) {
                if (eventId > lastId) write(exchange, REPLAY_EVENTS.get(eventId));
            }

            while (true) {
                write(exchange, ": heartbeat\n\n");
                Thread.sleep(15000);
            }
        } catch (IOException ignored) {
            // The client disconnected while the stream was open.
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
