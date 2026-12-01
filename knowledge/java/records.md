# Java Records

Language: Java
Version: Java 21
Difficulty: Intermediate
Category: 05 — Object-Oriented Programming
Prerequisites: Classes, Constructors, Equals and hashCode
Source: https://dev.java/learn/records/, https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10
Verification: code example executed successfully before inclusion.

## Definition

A record (standard since Java 16) is a concise, shallowly immutable data carrier. The compiler generates the canonical constructor, accessors, `equals`, `hashCode`, and `toString` from the component list.

## Core Concepts

### Compact constructor
A compact constructor validates or normalizes components without repeating assignments.

### Restrictions
Records are implicitly `final`, cannot extend other classes, and cannot declare instance fields beyond the components. They may implement interfaces and declare static members and extra methods.
Here, `final` prevents another class from subclassing the record; it does not prevent the record from overriding permitted inherited methods such as `toString`.

### Shallow immutability
Components are final, but a component that refers to a mutable object can still be changed.

### Record patterns (Java 21)
`if (o instanceof Point(int x, int y))` deconstructs a record.

## Syntax

```java
record Point(int x, int y) {
    Point {
        // validation
    }
}
```

## Code Example

```java
import java.util.List;
import java.util.Set;

public class Main {
    record Point(int x, int y) {
        Point {
            if (x < 0 || y < 0) throw new IllegalArgumentException("negative");
        }
        double distance() { return Math.sqrt(x * x + y * y); }
        static Point origin() { return new Point(0, 0); }
    }
    record Team(String name, List<String> members) {}

    public static void main(String[] args) {
        Point p = new Point(3, 4);
        System.out.println(p + " " + p.x() + " " + p.distance());
        System.out.println(p.equals(new Point(3, 4)) + " " + Set.of(p, Point.origin()).size());
        try {
            new Point(-1, 0);
        } catch (IllegalArgumentException e) {
            System.out.println("rejected: " + e.getMessage());
        }
        Object o = p;
        if (o instanceof Point(int x, int y) && x < y) {
            System.out.println("x<y: " + x + "," + y);
        }
        var members = new java.util.ArrayList<>(List.of("a"));
        Team t = new Team("T", members);
        members.add("b");
        System.out.println(t);
    }
}
```

## Expected Output

```text
Point[x=3, y=4] 3 5.0
true 2
rejected: negative
x<y: 3,4
Team[name=T, members=[a, b]]
```

## Explanation

The generated `toString` prints `Point[x=3, y=4]`. Equality is value-based. The compact constructor rejects invalid data. The `Team` record shows shallow immutability: the shared list changed after construction.

## Common Mistakes

- Assuming records are deeply immutable.
- Trying to add instance fields or extend a class.
- Using records as JPA-style mutable entities.

## Best Practices

- Use records for DTOs, value objects, map keys, and multi-value returns.
- Defensively copy mutable components with `List.copyOf` in the compact constructor.

## Practice Exercises

1. Create a `Range(int lo, int hi)` record that validates `lo <= hi`.
2. Make `Team` truly immutable.

## Related Topics

equals_and_hashcode, sealed_classes, pattern_matching, immutability
