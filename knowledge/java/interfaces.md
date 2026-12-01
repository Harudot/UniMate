# Java Interfaces and Default Methods

Language: Java
Version: Java 21
Difficulty: Intermediate
Category: 05 — Object-Oriented Programming
Prerequisites: Classes, Inheritance
Source: https://dev.java/learn/interfaces/, https://docs.oracle.com/javase/specs/jls/se21/html/jls-9.html
Verification: code example executed successfully before inclusion.

## Definition

An interface declares a contract of methods that implementing classes must provide. Interfaces support multiple implementation, default methods, static methods, and private helper methods.

## Core Concepts

### Implementing
A class uses `implements` and may implement many interfaces. Interface methods are implicitly `public`.

### Default methods
Methods with a body marked `default` provide optional behavior. If two interfaces supply the same default, the class must override it.

### Functional interfaces
An interface with a single abstract method can be targeted by a lambda.

### Interface vs abstract class
Interfaces hold no instance state and allow multiple inheritance of type; abstract classes can hold fields and constructors.

## Syntax

```java
interface Shape {
    double area();
    default String describe() { return "area " + area(); }
}
```

## Code Example

```java
public class Main {
    interface Shape {
        double area();
        default String describe() { return getClass().getSimpleName() + " area=" + String.format("%.2f", area()); }
        static Shape unitSquare() { return new Rect(1, 1); }
    }
    record Rect(double w, double h) implements Shape {
        public double area() { return w * h; }
    }
    record Circle(double r) implements Shape {
        public double area() { return Math.PI * r * r; }
        @Override public String describe() { return "round " + Shape.super.describe(); }
    }

    public static void main(String[] args) {
        Shape[] shapes = { new Rect(2, 3), new Circle(1), Shape.unitSquare() };
        for (Shape s : shapes) {
            System.out.println(s.describe());
        }
        Shape lambdaShape = () -> 10.0;
        System.out.println(lambdaShape.area());
    }
}
```

## Expected Output

```text
Rect area=6.00
round Circle area=3.14
Rect area=1.00
10.0
```

## Explanation

Each concrete type implements `area`. `Rect` inherits the default `describe`. `Circle` overrides it and calls the default through `Shape.super`. Because `Shape` has one abstract method, a lambda can implement it.

## Common Mistakes

- Forgetting `public` when implementing an interface method (weaker access is a compile error).
- Expecting interface fields to be instance fields; they are `public static final` constants.
- Not resolving a conflict between two default methods.

## Best Practices

- Program to interfaces (`List`, not `ArrayList`) in declarations.
- Keep interfaces small and focused.
- Use default methods mainly for evolving APIs.

## Practice Exercises

1. Define `Comparable`-like and `Printable` interfaces and implement both in one class.
2. Create two interfaces with the same default method and resolve the conflict.

## Related Topics

abstract_classes, polymorphism, lambda_expressions, records
