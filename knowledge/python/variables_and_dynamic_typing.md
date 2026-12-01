# Python Variables and Dynamic Typing

Language: Python
Version: Python 3.12
Difficulty: Beginner
Category: 01 — Fundamentals
Prerequisites: None
Source: https://docs.python.org/3.12/tutorial/introduction.html, https://docs.python.org/3.12/reference/datamodel.html, https://docs.python.org/3.12/reference/lexical_analysis.html#identifiers
Verification: code example executed successfully before inclusion.

## Definition

A Python variable is a name bound to an object. Python is dynamically typed: the type belongs to the object, not to the name, so one name can be rebound to objects of different types.

## Core Concepts

### Name binding
Assignment with `=` binds a name to an object. It does not declare a type or copy the value.

### Dynamic typing
Types are checked at run time. `type(x)` reports the type of the object currently bound to `x`.

### Identifier rules
Identifiers may contain letters, digits, and underscores, must not start with a digit, are case-sensitive, and must not be keywords such as `class` or `for`. Convention: `snake_case` for variables and functions.

## Syntax

```python
name = expression
a, b = 1, 2        # multiple assignment
x = y = 0           # chained assignment
```

## Code Example

```python
x = 10
print(type(x).__name__, x)
x = "ten"
print(type(x).__name__, x)
a, b = 1, 2
a, b = b, a
print(a, b)
user_name = "ada"
print(user_name.upper())
```

## Expected Output

```text
int 10
str ten
2 1
ADA
```

## Explanation

The name `x` is first bound to an `int`, then rebound to a `str`. No declaration is needed. The tuple swap `a, b = b, a` evaluates the right side first, then assigns both names.

## Common Mistakes

- Assuming `x = y` copies the object; both names refer to the same object.
- Using a keyword as a name (`class = 1` is a `SyntaxError`).
- Using a name before it is assigned, which raises `NameError`.
- Mixing `Total` and `total`; Python names are case-sensitive.

## Best Practices

- Use descriptive `snake_case` names.
- Name constants in `UPPER_CASE` by convention; Python does not enforce constants.
- Avoid shadowing built-ins such as `list`, `str`, or `id`.

## Practice Exercises

1. Swap two variables without a temporary variable.
2. Print the type of `3`, `3.0`, `'3'`, and `True`.
3. Explain why `1abc = 5` is invalid.

## Related Topics

mutability_and_immutability, strings, type_conversion
