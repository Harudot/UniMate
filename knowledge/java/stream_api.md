# Java Stream API: map, filter, reduce, collect

Language: Java
Version: Java 21
Difficulty: Intermediate
Category: 09 — Functional Programming
Prerequisites: Lambda expressions, Collections, Generics
Source: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/package-summary.html, https://dev.java/learn/streams/
Verification: code example executed successfully before inclusion.

## Definition

A `Stream<T>` is a lazy pipeline of operations over a data source. Intermediate operations (`filter`, `map`, `sorted`) return streams; terminal operations (`collect`, `reduce`, `forEach`, `count`) trigger execution. A stream can be consumed once.

## Core Concepts

### Laziness
No work happens until a terminal operation runs.

### Collectors
`Collectors.toList`, `toSet`, `joining`, `groupingBy`, `counting`, `partitioningBy`, and `toMap` build results. `Stream.toList()` (Java 16+) returns an unmodifiable list.

### Primitive streams
`IntStream`, `LongStream`, and `DoubleStream` avoid boxing and provide `sum`, `average`, `range`.

### Side effects
Avoid mutating external state inside stream operations.

## Code Example

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class Main {
    record Student(String name, int grade, String major) {}

    public static void main(String[] args) {
        List<Student> students = List.of(
            new Student("Ana", 90, "CS"), new Student("Bo", 72, "CS"),
            new Student("Cy", 85, "IT"), new Student("Di", 60, "IT"));
        List<String> top = students.stream()
            .filter(s -> s.grade() >= 80)
            .map(Student::name)
            .sorted()
            .toList();
        System.out.println(top);
        Map<String, Long> countByMajor = students.stream()
            .collect(Collectors.groupingBy(Student::major, Collectors.counting()));
        System.out.println(new java.util.TreeMap<>(countByMajor));
        double avg = students.stream().mapToInt(Student::grade).average().orElse(0);
        System.out.println(avg);
        int total = IntStream.rangeClosed(1, 5).reduce(0, Integer::sum);
        System.out.println(total);
        System.out.println(students.stream().map(Student::name).collect(Collectors.joining(", ", "[", "]")));
    }
}
```

## Expected Output

```text
[Ana, Cy]
{CS=2, IT=2}
76.75
15
[Ana, Bo, Cy, Di]
```

## Explanation

The pipeline filters, transforms, sorts, then collects. `groupingBy` builds a map; the TreeMap wrapper gives deterministic ordering for printing. `mapToInt` avoids boxing for numeric aggregation.

## Common Mistakes

- Reusing a consumed stream (`IllegalStateException`).
- Forgetting a terminal operation, so nothing runs.
- Modifying the source collection during the pipeline.
- Overusing parallel streams for small or I/O-bound workloads.

## Best Practices

- Keep lambdas short; use method references.
- Use primitive streams for numeric work.
- Prefer simple loops when they are clearer.

## Time and Space Complexity

Each stage is typically O(n); `sorted` is O(n log n).

## Practice Exercises

1. Find the longest word in a list using streams.
2. Partition numbers into even and odd.
3. Compute average grade per major.

## Related Topics

lambda_expressions, optional, collectors, parallel_streams
