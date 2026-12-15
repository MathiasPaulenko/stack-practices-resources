package com.stackpractices.notifications;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class NotificationContract {
    private NotificationContract() {
    }

    public static int compareStreamIds(String left, String right) {
        String[] leftParts = left.split("-", 2);
        String[] rightParts = right.split("-", 2);
        long leftTime = Long.parseLong(leftParts[0]);
        long rightTime = Long.parseLong(rightParts[0]);
        if (leftTime != rightTime) return leftTime < rightTime ? -1 : 1;
        long leftSeq = leftParts.length > 1 ? Long.parseLong(leftParts[1]) : 0;
        long rightSeq = rightParts.length > 1 ? Long.parseLong(rightParts[1]) : 0;
        if (leftSeq != rightSeq) return leftSeq < rightSeq ? -1 : 1;
        return 0;
    }

    public static boolean isStreamId(String value) {
        return value != null && value.matches("\\d+-\\d+");
    }

    public static ReplayPlan replayPlan(List<Map<String, Object>> entries, String lastSeen) {
        if (lastSeen == null || lastSeen.isEmpty()) return ReplayPlan.live();
        if (!isStreamId(lastSeen)) return ReplayPlan.gap("invalid-cursor");
        if (lastSeen.equals("0-0")) return ReplayPlan.replay(entries);
        if (entries.isEmpty()) return ReplayPlan.live();

        String firstId = (String) entries.get(0).get("id");
        if (compareStreamIds(lastSeen, firstId) < 0) return ReplayPlan.gap("cursor-expired");

        List<Map<String, Object>> missed = new ArrayList<>();
        for (Map<String, Object> entry : entries) {
            if (compareStreamIds((String) entry.get("id"), lastSeen) > 0) missed.add(entry);
        }
        return ReplayPlan.replay(missed);
    }

    public static final class ReplayPlan {
        public final String status;
        public final String reason;
        public final List<Map<String, Object>> entries;

        private ReplayPlan(String status, String reason, List<Map<String, Object>> entries) {
            this.status = status;
            this.reason = reason;
            this.entries = entries;
        }

        static ReplayPlan live() {
            return new ReplayPlan("live", null, List.of());
        }

        static ReplayPlan gap(String reason) {
            return new ReplayPlan("gap", reason, List.of());
        }

        static ReplayPlan replay(List<Map<String, Object>> entries) {
            return new ReplayPlan("replay", null, entries);
        }
    }

    @FunctionalInterface
    public interface Sender<T> {
        void send(T socket, String encoded) throws Exception;
    }

    public static final class LocalDelivery<T> {
        private final Map<String, Set<T>> targets = new HashMap<>();

        public synchronized void join(String target, T socket) {
            targets.computeIfAbsent(target, ignored -> new HashSet<>()).add(socket);
        }

        public synchronized void leave(String target, T socket) {
            Set<T> sockets = targets.get(target);
            if (sockets == null) return;
            sockets.remove(socket);
            if (sockets.isEmpty()) targets.remove(target);
        }

        public synchronized int deliver(String target, String encoded, Sender<T> sender) {
            Set<T> sockets = targets.get(target);
            if (sockets == null) return 0;

            int delivered = 0;
            for (T socket : new ArrayList<>(sockets)) {
                try {
                    sender.send(socket, encoded);
                    delivered++;
                } catch (Exception ignored) {
                    leave(target, socket);
                }
            }
            return delivered;
        }
    }
}
