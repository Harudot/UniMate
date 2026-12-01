# Java ArrayList

Language: Java
Version: Java 21
Difficulty: Beginner
Category: 06 — Arrays and Collections
Prerequisites: Arrays, Generics basics
Source: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayList.html, https://dev.java/learn/collections/
Verification: code example executed successfully before inclusion.

## Definition

`ArrayList<E>` is a resizable array implementation of `List<E>`. It keeps insertion order, allows duplicates and nulls, and gives O(1) indexed access.

## Core Concepts

### Common operations
`add`, `add(index, e)`, `get`, `set`, `remove(index)`, `remove(Object)`, `contains`, `indexOf`, `size`, `isEmpty`, `clear`.

### Boxed types
Lists store objects: use `List<Integer>`, not `List<int>`.

### remove overload trap
For `List<Integer>`, `remove(int index)` and `remove(Object o)` are different; pass `Integer.valueOf(x)` to remove by value.

### Fail-fast iteration
Structurally modifying a list during a for-each loop throws `ConcurrentModificationException`; use `Iterator.remove` or `removeIf`.

### Immutable factories
`List.of(...)` returns an unmodifiable list.

## Code Example

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<Integer> nums = new ArrayList<>(List.of(5, 3, 8, 1));
        nums.add(9);
        nums.add(0, 7);
        System.out.println(nums);
        nums.remove(0);
        nums.remove(Integer.valueOf(8));
        System.out.println(nums);
        Collections.sort(nums);
        System.out.println(nums + " " + nums.indexOf(5));
        nums.removeIf(n -> n % 2 == 1);
        System.out.println(nums);
        try {
            List.of(1).add(2);
        } catch (UnsupportedOperationException e) {
            System.out.println("immutable list");
        }
        try {
            for (Integer n : new ArrayList<>(List.of(1, 2, 3))) { }
            List<Integer> temp = new ArrayList<>(List.of(1, 2, 3));
            for (Integer n : temp) { temp.remove(n); }
        } catch (java.util.ConcurrentModificationException e) {
            System.out.println("ConcurrentModificationException");
        }
    }
}
```

## Expected Output

```text
[7, 5, 3, 8, 1, 9]
[5, 3, 1, 9]
[1, 3, 5, 9] 2
[]
immutable list
ConcurrentModificationException
```

## Explanation

`remove(0)` removes by index, `remove(Integer.valueOf(8))` removes by value. `removeIf` is the safe way to delete during traversal. `List.of` creates an unmodifiable list.

## Common Mistakes

- Confusing `remove(int)` and `remove(Object)`.
- Modifying a list inside a for-each loop.
- Declaring the variable as `ArrayList` instead of `List`.

## Best Practices

- Declare as `List<E>`.
- Pre-size with `new ArrayList<>(capacity)` when the size is known.
- Use `LinkedList` rarely; `ArrayList` or `ArrayDeque` is usually faster.

## Time and Space Complexity

| Operation | Time |
|---|---|
| get / set | O(1) |
| add at end | O(1) amortized |
| add / remove at index | O(n) |
| contains / indexOf | O(n) |

## Practice Exercises

1. Remove all negative numbers with `removeIf`.
2. Merge two sorted lists.
3. Explain the output of removing 1 from `List<Integer>` with `remove(1)`.

## Related Topics

linkedlist, iterator, comparator, collections_utility_class
