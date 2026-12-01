# Java 21 Virtual Threads

Language: Java
Version: Java 21
Difficulty: Advanced
Category: 11 — Concurrency
Prerequisites: Threads, ExecutorService
Source: https://dev.java/learn/virtual-threads/, https://openjdk.org/jeps/444
Verification: code example executed successfully before inclusion.

## Definition

Virtual threads (final in Java 21, JEP 444) are lightweight threads managed by the JVM and scheduled onto a small pool of platform carrier threads. They allow a thread-per-task style for blocking I/O workloads at very high concurrency.

## Core Concepts

### Creating
`Thread.ofVirtual().start(runnable)`, `Thread.startVirtualThread(runnable)`, or `Executors.newVirtualThreadPerTaskExecutor()`.

### When they help
Many concurrent tasks that mostly wait on blocking I/O (HTTP, database).

### When they do not help
CPU-bound work gains nothing beyond the number of cores.

### Do not pool
Create one virtual thread per task rather than pooling them.

### Pinning
Blocking inside a `synchronized` block can pin a virtual thread to its carrier in Java 21; prefer `ReentrantLock` in hot blocking paths.

## Code Example

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class Main {
    public static void main(String[] args) throws Exception {
        Thread vt = Thread.ofVirtual().name("worker-1").start(() ->
            System.out.println("virtual=" + Thread.currentThread().isVirtual()));
        vt.join();

        AtomicInteger done = new AtomicInteger();
        try (ExecutorService ex = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<Integer>> results = new ArrayList<>();
            for (int i = 0; i < 1000; i++) {
                final int id = i;
                results.add(ex.submit(() -> {
                    Thread.sleep(Duration.ofMillis(50));
                    done.incrementAndGet();
                    return id;
                }));
            }
            long sum = 0;
            for (Future<Integer> f : results) sum += f.get();
            System.out.println("sum=" + sum);
        }
        System.out.println("done=" + done.get());
    }
}
```

## Expected Output

```text
virtual=true
sum=499500
done=1000
```

## Explanation

1000 tasks that each sleep 50 ms run concurrently on virtual threads, so the whole run takes far less than 50 seconds. The executor is `AutoCloseable` (Java 19+), so try-with-resources waits for tasks to finish.

## Common Mistakes

- Pooling virtual threads.
- Using them for CPU-heavy loops and expecting speedups.
- Holding `synchronized` locks across blocking calls.
- Using `ThreadLocal` heavily with millions of threads.

## Best Practices

- Use one virtual thread per task for blocking I/O.
- Limit access to scarce resources with a `Semaphore`, not a thread pool size.
- Use Java 21 or later; they are not final in earlier releases.

## Practice Exercises

1. Compare the time for 10,000 sleeping tasks on virtual threads and a fixed pool of 100 platform threads.
2. Explain why a CPU-bound task does not benefit.

## Related Topics

executorservice, completablefuture, synchronization, java_memory_model
