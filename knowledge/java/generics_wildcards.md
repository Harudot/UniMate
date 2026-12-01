# Java Generic Methods, Bounded Types, and Wildcards

Language: Java
Version: Java 21
Difficulty: Advanced
Category: 07 — Generics
Prerequisites: Interfaces, ArrayList, Inheritance
Source: https://dev.java/learn/generics/, https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.5.1, https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.4.4
Verification: code example executed successfully before inclusion.

## Definition

Generics let classes and methods operate on type parameters checked at compile time. Wildcards (`?`) express flexible relationships between parameterized types.

## Core Concepts

### Bounded type parameter
`<T extends Comparable<T>>` restricts T to types comparable with themselves.

### Invariance
`List<Integer>` is not a subtype of `List<Number>`.

### Upper-bounded wildcard
`List<? extends Number>` can be read as Number but not added to (producer).

### Lower-bounded wildcard
`List<? super Integer>` accepts Integer additions but reads only as Object (consumer).

### PECS
Producer Extends, Consumer Super.

### Type erasure
Generic type arguments are erased at run time, so `new T()` and `instanceof List<String>` are not allowed.

## Code Example

```java
import java.util.ArrayList;
import java.util.List;

public class Main {
    static <T extends Comparable<T>> T max(List<T> items) {
        T best = items.get(0);
        for (T t : items) if (t.compareTo(best) > 0) best = t;
        return best;
    }
    static double sum(List<? extends Number> nums) {
        double s = 0;
        for (Number n : nums) s += n.doubleValue();
        return s;
    }
    static void fill(List<? super Integer> sink) {
        for (int i = 1; i <= 3; i++) sink.add(i);
    }

    public static void main(String[] args) {
        System.out.println(max(List.of(3, 9, 4)) + " " + max(List.of("pear", "apple")));
        System.out.println(sum(List.of(1, 2.5, 3L)));
        List<Number> numbers = new ArrayList<>();
        List<Object> objects = new ArrayList<>();
        fill(numbers);
        fill(objects);
        System.out.println(numbers + " " + objects);
        List<String> strs = new ArrayList<>();
        List<Integer> ints = new ArrayList<>();
        System.out.println(strs.getClass() == ints.getClass());
    }
}
```

## Expected Output

```text
9 pear
6.5
[1, 2, 3] [1, 2, 3]
true
```

## Explanation

`max` works for any self-comparable type. `sum` reads from a producer of `Number`. `fill` writes into a consumer that accepts `Integer`. The last line prints true because both lists are the same runtime class after type erasure.

## Common Mistakes

- Assuming `List<Integer>` can be passed as `List<Number>`.
- Trying to `add` to a `List<? extends Number>`.
- Creating generic arrays (`new T[10]`).
- Using raw types, which disable type checking.

## Best Practices

- Use PECS to design flexible APIs.
- Avoid raw types.
- Prefer generic methods over casting.

## Practice Exercises

1. Write `copy(List<? super T> dest, List<? extends T> src)`.
2. Explain why `List<?>` is read-only except for `null`.

## Related Topics

arraylist, comparator, interfaces, type_erasure
