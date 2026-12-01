# Python Exceptions: try, except, else, finally, raise

Language: Python
Version: Python 3.12
Difficulty: Beginner
Category: 07 — Exceptions
Prerequisites: Function Parameters and Arguments
Source: https://docs.python.org/3.12/tutorial/errors.html, https://docs.python.org/3.12/library/exceptions.html
Verification: code example executed successfully before inclusion.

## Definition

Exception handling separates normal logic from error handling. `try` wraps risky code, `except` handles specific exceptions, `else` runs if no exception occurred, `finally` always runs, and `raise` signals an error.

## Core Concepts

### Exception hierarchy
All built-in exceptions derive from `BaseException`. Application errors normally derive from `Exception`.

### Order of except clauses
The first matching `except` clause runs, so list specific exceptions before general ones.

### Custom exceptions
Subclass `Exception` to create domain-specific errors.

### Chaining
`raise NewError(...) from original` records the cause in `__cause__`.

## Syntax

```python
try:
    ...
except SomeError as e:
    ...
else:
    ...
finally:
    ...
```

## Code Example

```python
class InvalidAgeError(ValueError):
    pass

def parse_age(text):
    try:
        age = int(text)
    except ValueError as e:
        raise InvalidAgeError(f"not a number: {text!r}") from e
    if age < 0:
        raise InvalidAgeError("age cannot be negative")
    return age

for raw in ["21", "abc", "-4"]:
    try:
        result = parse_age(raw)
    except InvalidAgeError as err:
        print("error:", err, "| cause:", type(err.__cause__).__name__)
    else:
        print("ok:", result)
    finally:
        print("checked", raw)
```

## Expected Output

```text
ok: 21
checked 21
error: not a number: 'abc' | cause: ValueError
checked abc
error: age cannot be negative | cause: NoneType
checked -4
```

## Explanation

`int('abc')` raises `ValueError`, which is converted to `InvalidAgeError` with the original attached as the cause. The `else` block runs only when no exception occurs; `finally` runs in every case.

## Common Mistakes

- Using a bare `except:` or catching `Exception` and ignoring it silently.
- Putting too much code inside `try`.
- Placing a broad handler before a specific one.
- Using exceptions for ordinary control flow where a simple check is clearer.

## Best Practices

- Catch the narrowest exception that you can handle.
- Use `raise ... from ...` to preserve context.
- Use context managers (`with`) for cleanup instead of manual `finally` when possible.

## Practice Exercises

1. Write a safe division function that raises a custom error on zero.
2. Read integers from user input until valid.
3. Explain when `else` is better than adding code to `try`.

## Related Topics

context_managers, custom_exceptions, logging
