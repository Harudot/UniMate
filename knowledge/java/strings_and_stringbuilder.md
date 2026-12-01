# Java Strings and StringBuilder

Language: Java
Version: Java 21
Difficulty: Beginner
Category: 02 — Data Types and Operators
Prerequisites: Primitive Types
Source: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html, https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/StringBuilder.html, https://dev.java/learn/strings/
Verification: code example executed successfully before inclusion.

## Definition

`String` is an immutable sequence of UTF-16 characters. `StringBuilder` is a mutable character buffer for efficient repeated modification.

## Core Concepts

### Immutability
String methods return new strings; the original never changes.

### Equality
`==` compares references. `equals()` compares content. String literals are interned, so `"a" == "a"` is usually true, but runtime-created strings are not.

### Text blocks
Triple-quote text blocks (standard since Java 15) hold multi-line text.

### Useful methods
`length`, `charAt`, `substring`, `indexOf`, `split`, `strip`, `repeat`, `isBlank`, `formatted`.

## Code Example

```java
public class Main {
    public static void main(String[] args) {
        String a = "java";
        String b = new String("java");
        System.out.println(a == b);
        System.out.println(a.equals(b));
        System.out.println(a.toUpperCase() + " " + a);
        System.out.println("  hi  ".strip().repeat(2));
        System.out.println(String.join(",", "x", "y", "z"));
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 5; i++) {
            sb.append(i).append(' ');
        }
        System.out.println(sb.toString().trim());
        System.out.println(sb.reverse().toString().trim());
        String block = """
            Hello,
            "block"
            """;
        System.out.print(block);
    }
}
```

## Expected Output

```text
false
true
JAVA java
hihi
x,y,z
0 1 2 3 4
4 3 2 1 0
Hello,
"block"
```

## Explanation

`new String(...)` creates a separate object, so `==` is false while `equals` is true. `toUpperCase` returns a new string. The loop appends to one buffer instead of creating many temporary strings.

## Common Mistakes

- Comparing strings with `==`.
- Concatenating in a loop with `+=` for large inputs.
- Forgetting that `substring(begin, end)` excludes `end`.
- Calling methods on a `null` string (`NullPointerException`).

## Best Practices

- Use `equals`, or `Objects.equals` when null is possible.
- Use `StringBuilder` for loops; modern compilers optimize simple concatenation but not loops.
- Use `String.format` or `formatted` for readable output.

## Time and Space Complexity

`charAt` is O(1). `substring`, `concat`, and `indexOf` are O(n). `StringBuilder.append` is amortized O(1) per character.

## Practice Exercises

1. Check whether a string is a palindrome.
2. Count vowels.
3. Reverse the words in a sentence.

## Related Topics

primitive_types_and_casting, equals_and_hashcode, regular_expressions
