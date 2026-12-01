# Java Method Overloading and Pass-by-Value

Language: Java
Version: Java 21
Difficulty: Beginner
Category: 04 — Methods
Prerequisites: Classes, Primitive Types
Source: https://dev.java/learn/methods/, https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.4.9, https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.12
Verification: code example executed successfully before inclusion.

## Definition

Overloading defines several methods with the same name and different parameter lists. Java always passes arguments by value: primitives pass a copy of the value, and references pass a copy of the reference.

## Core Concepts

### Overload resolution
The compiler chooses by parameter types at compile time: exact match, then widening, then boxing, then varargs. Return type alone cannot distinguish overloads.

### Reference copies
A method can mutate the object a reference points to, but reassigning the parameter does not change the caller's variable.

### Varargs
`int... nums` receives zero or more arguments as an array.

## Code Example

```java
import java.util.ArrayList;
import java.util.List;

public class Main {
    static String show(int x) { return "int " + x; }
    static String show(long x) { return "long " + x; }
    static String show(double x) { return "double " + x; }
    static String show(Object x) { return "object " + x; }
    static int sum(int... nums) {
        int t = 0;
        for (int n : nums) t += n;
        return t;
    }
    static void changePrimitive(int n) { n = 99; }
    static void mutate(List<String> list) { list.add("added"); }
    static void reassign(List<String> list) { list = new ArrayList<>(); list.add("lost"); }

    public static void main(String[] args) {
        System.out.println(show(5));
        System.out.println(show(5L));
        System.out.println(show(5.0f));
        System.out.println(show("s"));
        System.out.println(show(Integer.valueOf(7)));
        System.out.println(sum() + " " + sum(1, 2, 3));
        int n = 1;
        changePrimitive(n);
        List<String> names = new ArrayList<>();
        mutate(names);
        reassign(names);
        System.out.println(n + " " + names);
    }
}
```

## Expected Output

```text
int 5
long 5
double 5.0
object s
object 7
0 6
1 [added]
```

## Explanation

`show(5.0f)` widens float to double. `show(Integer.valueOf(7))` picks `Object` over unboxing because boxing/unboxing is considered only after subtyping and widening. The caller's `n` is unchanged. `mutate` modifies the shared list, but `reassign` only changes the local copy of the reference.

## Common Mistakes

- Saying Java passes objects by reference.
- Expecting overloads to be selected by the runtime type (overloading is compile-time; overriding is runtime).
- Creating ambiguous overloads with `null` arguments.

## Best Practices

- Keep overloads semantically consistent.
- Avoid overloading with varargs when other overloads exist.

## Practice Exercises

1. Write a `swap` method that fails to swap two ints, and explain why.
2. Write overloaded `max` methods for int, double, and three ints.

## Related Topics

classes, method_overriding, generics
