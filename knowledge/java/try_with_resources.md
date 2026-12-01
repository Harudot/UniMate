# Java Exceptions: try-catch-finally and try-with-resources

Language: Java
Version: Java 21
Difficulty: Intermediate
Category: 08 — Exceptions
Prerequisites: Classes, Interfaces
Source: https://dev.java/learn/exceptions/, https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20.3, https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/AutoCloseable.html
Verification: code example executed successfully before inclusion.

## Definition

Exceptions are objects that signal abnormal conditions. Checked exceptions must be caught or declared with `throws`; unchecked exceptions (subclasses of `RuntimeException` and `Error`) need not be. Try-with-resources automatically closes `AutoCloseable` resources.

## Core Concepts

### Hierarchy
`Throwable` splits into `Error` and `Exception`; `RuntimeException` is the unchecked branch of `Exception`.

### Closing order
Resources are closed in reverse order of declaration, before catch or finally blocks run.

### Suppressed exceptions
If both the body and `close()` throw, the body's exception is primary and the close exception is attached as suppressed.

### Multi-catch
`catch (A | B e)` handles several unrelated exception types.

## Code Example

```java
public class Main {
    static class ResourceException extends Exception {
        ResourceException(String msg) { super(msg); }
    }
    static class Res implements AutoCloseable {
        final String name;
        Res(String name) { this.name = name; System.out.println("open " + name); }
        void work(boolean fail) throws ResourceException {
            if (fail) throw new ResourceException("work failed on " + name);
        }
        @Override public void close() { System.out.println("close " + name); }
    }

    public static void main(String[] args) {
        try (Res a = new Res("A"); Res b = new Res("B")) {
            a.work(false);
            b.work(true);
        } catch (ResourceException e) {
            System.out.println("caught: " + e.getMessage());
        } finally {
            System.out.println("finally");
        }
        try {
            Object s = "text";
            Integer i = (Integer) s;
        } catch (ClassCastException | NullPointerException e) {
            System.out.println("unchecked: " + e.getClass().getSimpleName());
        }
    }
}
```

## Expected Output

```text
open A
open B
close B
close A
caught: work failed on B
finally
unchecked: ClassCastException
```

## Explanation

Resources close in reverse order (B then A) before the catch block runs. `ClassCastException` is unchecked, so no `throws` declaration is needed.

## Common Mistakes

- Catching `Exception` or `Throwable` too broadly.
- Swallowing exceptions with an empty catch block.
- Returning from `finally`, which hides exceptions.
- Not closing resources manually when try-with-resources is available.

## Best Practices

- Use try-with-resources for files, streams, sockets, and JDBC objects.
- Throw specific exceptions with helpful messages and pass the cause.
- Do not use exceptions for ordinary control flow.

## Practice Exercises

1. Write a class implementing `AutoCloseable` that logs open and close.
2. Make `close()` throw and inspect `getSuppressed()`.

## Related Topics

custom_exceptions, java_io, files_and_nio, logging
