# Python Decorators

Language: Python
Version: Python 3.12
Difficulty: Intermediate
Category: 10 — Intermediate Python
Prerequisites: Function Parameters, Closures, Higher-order functions
Source: https://docs.python.org/3.12/reference/compound_stmts.html#function-definitions, https://docs.python.org/3.12/library/functools.html#functools.wraps
Verification: code example executed successfully before inclusion.

## Definition

A decorator is a callable that takes a function (or class) and returns a replacement. The syntax `@decorator` above a definition is shorthand for `name = decorator(name)`.

## Core Concepts

### Wrapper functions
Most decorators define an inner `wrapper(*args, **kwargs)` that adds behavior before or after calling the original.

### functools.wraps
Apply `@functools.wraps(func)` to the wrapper to preserve the original `__name__` and docstring.

### Decorators with arguments
A decorator factory is a function that returns a decorator, giving three nested levels.

## Syntax

```python
@decorator
def func(): ...

@factory(arg)
def func(): ...
```

## Code Example

```python
import functools

def log_calls(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        print(f"calling {func.__name__}{args}")
        result = func(*args, **kwargs)
        print(f"{func.__name__} returned {result}")
        return result
    return wrapper

def repeat(times):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            return [func(*args, **kwargs) for _ in range(times)]
        return wrapper
    return decorator

@log_calls
def add(a, b):
    return a + b

@repeat(3)
def hello(name):
    return f"hi {name}"

add(2, 3)
print(add.__name__)
print(hello("sam"))
```

## Expected Output

```text
calling add(2, 3)
add returned 5
add
['hi sam', 'hi sam', 'hi sam']
```

## Explanation

`@log_calls` rebinds `add` to `wrapper`. `functools.wraps` keeps the name `add`. `repeat(3)` is evaluated first and returns the real decorator.

## Common Mistakes

- Forgetting `return` in the wrapper, which makes the decorated function return `None`.
- Omitting `functools.wraps`, which breaks introspection and debugging.
- Forgetting parentheses on a decorator factory (`@repeat` instead of `@repeat(3)`).

## Best Practices

- Accept `*args, **kwargs` so the decorator works with any signature.
- Keep decorators single-purpose (logging, timing, caching).
- Consider `functools.lru_cache` before writing a custom cache.

## Practice Exercises

1. Write a `timer` decorator that prints elapsed time.
2. Write a `retry(times)` decorator.
3. Stack two decorators and predict the call order.

## Related Topics

closures, higher_order_functions, functools, type_hints
