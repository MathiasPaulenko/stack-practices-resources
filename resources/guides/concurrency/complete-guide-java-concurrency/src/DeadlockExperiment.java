import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.CountDownLatch;

final class DeadlockExperiment {
    private DeadlockExperiment() {
    }

    static void run(Map<String, String> options) throws Exception {
        Object lockA = new Object();
        Object lockB = new Object();
        CountDownLatch bothHoldFirstLock = new CountDownLatch(2);

        Thread first = new Thread(() -> {
            synchronized (lockA) {
                bothHoldFirstLock.countDown();
                await(bothHoldFirstLock);
                synchronized (lockB) {
                    // Never reached in the deadlocked run.
                }
            }
        }, "deadlock-demo-a");
        Thread second = new Thread(() -> {
            synchronized (lockB) {
                bothHoldFirstLock.countDown();
                await(bothHoldFirstLock);
                synchronized (lockA) {
                    // Never reached in the deadlocked run.
                }
            }
        }, "deadlock-demo-b");
        first.setDaemon(true);
        second.setDaemon(true);
        first.start();
        second.start();

        ThreadMXBean threadBean = ManagementFactory.getThreadMXBean();
        long[] deadlocked = null;
        for (int i = 0; i < 40 && deadlocked == null; i++) {
            Thread.sleep(25);
            deadlocked = threadBean.findDeadlockedThreads();
        }
        if (deadlocked == null) {
            System.out.println("deadlockDetected=false");
            return;
        }
        System.out.println("deadlockDetected=true");
        for (ThreadInfo info : threadBean.getThreadInfo(deadlocked, true, true)) {
            if (info == null) {
                continue;
            }
            System.out.printf(Locale.ROOT,
                    "thread=%s,state=%s,lock=%s,lockOwner=%s%n",
                    info.getThreadName(),
                    info.getThreadState(),
                    info.getLockName(),
                    info.getLockOwnerName());
            StackTraceElement[] stack = info.getStackTrace();
            for (int i = 0; i < Math.min(5, stack.length); i++) {
                System.out.println("  at " + stack[i]);
            }
        }
    }

    private static void await(CountDownLatch latch) {
        try {
            latch.await();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }
}
