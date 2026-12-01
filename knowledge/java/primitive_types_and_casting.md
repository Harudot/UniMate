# Java Primitive Types and Type Casting

Language: Java
Version: Java 21
Difficulty: Beginner
Category: 02 — Data Types and Operators
Prerequisites: None
Source: https://dev.java/learn/language-basics/, https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html, https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html
Verification: code example executed successfully before inclusion.

## Definition

Java has eight primitive types: byte, short, int, long, float, double, char, and boolean. They store values directly, have fixed sizes, and are not objects.

## Core Concepts

### Sizes and ranges
byte 8-bit, short 16-bit, int 32-bit, long 64-bit signed integers; char 16-bit unsigned UTF-16 code unit; float 32-bit and double 64-bit IEEE 754; boolean true/false.

### Widening conversion
A smaller type converts automatically to a larger one (for example int to long, int to double).

### Narrowing conversion
Converting to a smaller type requires an explicit cast and may lose information or overflow silently.

### Integer division
Dividing two ints gives an int with the fraction discarded.

## Syntax

```java
int x = 10;
long y = x;           // widening
int z = (int) 3.9;    // narrowing, z == 3
```

## Code Example

```java
public class Main {
    public static void main(String[] args) {
        int big = Integer.MAX_VALUE;
        System.out.println(big + 1);
        long safe = (long) big + 1;
        System.out.println(safe);
        System.out.println((int) 3.99);
        System.out.println((byte) 200);
        System.out.println(7 / 2);
        System.out.println(7 / 2.0);
        char c = 'A';
        System.out.println(c + 1);
        System.out.println((char) (c + 1));
        System.out.println(0.1 + 0.2);
    }
}
```

## Expected Output

```text
-2147483648
2147483648
3
-56
3
3.5
66
B
0.30000000000000004
```

## Explanation

Integer overflow wraps around to a negative value. Casting before the addition avoids it. Casting a double to int truncates toward zero. `char + int` is promoted to `int`. Floating-point values are binary approximations.

## Common Mistakes

- Expecting `7 / 2` to be 3.5.
- Ignoring silent overflow of int arithmetic.
- Comparing floating-point numbers with `==`.
- Casting after the arithmetic instead of before it.

## Best Practices

- Use `int` by default, `long` for large values, `double` for decimals.
- Use `BigDecimal` for money.
- Use `Math.addExact` to detect overflow.

## Practice Exercises

1. Predict the value of `(byte) 130`.
2. Compute the average of two ints as a double.
3. Detect overflow with `Math.addExact`.

## Related Topics

wrapper_classes, strings, operators
