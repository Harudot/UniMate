# Java Switch Statements and Switch Expressions

Language: Java
Version: Java 21
Difficulty: Intermediate
Category: 03 — Control Flow
Prerequisites: If statements, Enums
Source: https://dev.java/learn/switch-expressions/, https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28, https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11
Verification: code example executed successfully before inclusion.

## Definition

A switch selects a branch by value. Switch expressions (standard since Java 14) produce a value, use `->` arrows without fall-through, and must be exhaustive. Java 21 adds pattern matching for switch as a standard feature.

## Core Concepts

### Arrow form
`case A, B -> expression;` has no fall-through and needs no `break`.

### yield
In a block branch of a switch expression, `yield value;` returns the result.

### Exhaustiveness
A switch expression must cover all values; with enums or sealed types the compiler can verify this without `default`.

### Pattern matching (Java 21)
`case Circle c ->` and `case Integer i when i > 10 ->` match types with optional guards.

## Syntax

```java
int r = switch (value) {
    case 1, 2 -> 10;
    default -> 0;
};
```

## Code Example

```java
public class Main {
    enum Day { MON, TUE, SAT, SUN }
    sealed interface Shape permits Circle, Square {}
    record Circle(double r) implements Shape {}
    record Square(double side) implements Shape {}

    static String kind(Day d) {
        return switch (d) {
            case SAT, SUN -> "weekend";
            case MON, TUE -> {
                String s = "week";
                yield s + "day";
            }
        };
    }

    static double area(Shape s) {
        return switch (s) {
            case Circle c -> Math.PI * c.r() * c.r();
            case Square q -> q.side() * q.side();
        };
    }

    static String label(Object o) {
        return switch (o) {
            case Integer i when i > 10 -> "big int";
            case Integer i -> "int";
            case String s -> "string of " + s.length();
            case null -> "null";
            default -> "other";
        };
    }

    public static void main(String[] args) {
        System.out.println(kind(Day.SAT) + " " + kind(Day.MON));
        System.out.printf("%.2f %.1f%n", area(new Circle(1)), area(new Square(3)));
        System.out.println(label(42) + ", " + label(5) + ", " + label("hey") + ", " + label(null) + ", " + label(2.5));
    }
}
```

## Expected Output

```text
weekend weekday
3.14 9.0
big int, int, string of 3, null, other
```

## Explanation

The enum switch needs no `default` because all constants are listed. The sealed interface lets the compiler verify exhaustiveness for `area`. `label` uses type patterns, a guard (`when`), and a `case null` branch.

## Common Mistakes

- Forgetting `break` in old-style `case X:` switches, causing fall-through.
- Mixing `->` and `:` forms in one switch.
- Placing a more general pattern before a more specific one (compile error: dominated label).
- Using Java earlier than 21 for pattern matching.

## Best Practices

- Prefer arrow-form switch expressions for new code.
- Use sealed types or enums to get compiler-checked exhaustiveness.

## Practice Exercises

1. Convert a month number to its day count using a switch expression.
2. Add a `Triangle` record and observe the compile error in `area`.

## Related Topics

enums, records, sealed_classes, pattern_matching
