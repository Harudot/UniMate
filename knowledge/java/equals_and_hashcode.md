# Java equals() and hashCode() Contract

Language: Java
Version: Java 21
Difficulty: Intermediate
Category: 05 — Object-Oriented Programming
Prerequisites: Classes, Object Class, HashMap basics
Source: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Object.html#equals(java.lang.Object), https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Objects.html
Verification: code example executed successfully before inclusion.

## Definition

`equals` defines logical equality and `hashCode` returns an int used by hash-based collections. Contract: equal objects must have equal hash codes. Unequal objects may share a hash code.

## Core Concepts

### equals contract
Reflexive, symmetric, transitive, consistent, and `x.equals(null)` is false.

### Hash collections
`HashMap` and `HashSet` find a bucket with `hashCode` then compare with `equals`. Overriding only one breaks lookups.

### Mutable keys
Changing fields used by `hashCode` while the object is in a hash collection makes it unreachable.

## Code Example

```java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public class Main {
    static class Good {
        final int id; final String name;
        Good(int id, String name) { this.id = id; this.name = name; }
        @Override public boolean equals(Object o) {
            if (this == o) return true;
            if (!(o instanceof Good g)) return false;
            return id == g.id && Objects.equals(name, g.name);
        }
        @Override public int hashCode() { return Objects.hash(id, name); }
    }
    static class OnlyEquals {
        final int id;
        OnlyEquals(int id) { this.id = id; }
        @Override public boolean equals(Object o) { return o instanceof OnlyEquals e && e.id == id; }
    }

    public static void main(String[] args) {
        Set<Good> good = new HashSet<>();
        good.add(new Good(1, "a"));
        System.out.println(good.contains(new Good(1, "a")));
        Set<OnlyEquals> bad = new HashSet<>();
        bad.add(new OnlyEquals(1));
        System.out.println(new OnlyEquals(1).equals(new OnlyEquals(1)));
        System.out.println(bad.contains(new OnlyEquals(1)));
    }
}
```

## Expected Output

```text
true
true
false
```

## Explanation

`Good` overrides both methods, so lookup succeeds. `OnlyEquals` reports equal objects but a hash-based lookup normally fails because the identity-based default `hashCode` differs. The third line is typically `false`, but the contract violation means the behavior is not guaranteed.

## Common Mistakes

- Overriding `equals` without `hashCode`.
- Writing `equals(Good g)` (an overload) instead of `equals(Object o)`.
- Using mutable fields in `hashCode` for objects stored as keys.

## Best Practices

- Use `Objects.equals` and `Objects.hash`.
- Prefer records, which generate correct implementations.
- Annotate overrides with `@Override`.

## Practice Exercises

1. Implement equals/hashCode for a `Student` class.
2. Demonstrate a lost HashSet entry after mutating a key.

## Related Topics

records, hashmap, hash_table, object_class
