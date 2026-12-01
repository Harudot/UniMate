# Python Function Parameters and Arguments

Language: Python
Version: Python 3.12
Difficulty: Beginner
Category: 05 — Functions
Prerequisites: Python Variables and Dynamic Typing
Source: https://docs.python.org/3.12/tutorial/controlflow.html#defining-functions, https://docs.python.org/3.12/tutorial/controlflow.html#more-on-defining-functions, https://docs.python.org/3.12/reference/compound_stmts.html#function-definitions
Verification: code example executed successfully before inclusion.

## Definition

Parameters are the names in a function definition; arguments are the values passed in a call. Python supports positional, keyword, default, variadic, positional-only, and keyword-only parameters.

## Core Concepts

### Default arguments
Defaults are evaluated once, at function definition time.

### Keyword arguments
Call with `name=value` to pass by name.

### Variadic parameters
`*args` collects extra positional arguments into a tuple. `**kwargs` collects extra keyword arguments into a dict.

### Positional-only and keyword-only
Parameters before `/` are positional-only. Parameters after `*` or `*args` are keyword-only.

## Syntax

```python
def f(a, b, /, c, *, d, e=0, **kwargs): ...
def g(*args, **kwargs): ...
```

## Code Example

```python
def describe(a, b, /, c=3, *, sep="-"):
    return sep.join(str(v) for v in (a, b, c))

print(describe(1, 2))
print(describe(1, 2, 5, sep="+"))

def total(*args, **kwargs):
    return sum(args), kwargs

print(total(1, 2, 3, scale=2))

def bad_append(x, bucket=[]):
    bucket.append(x)
    return bucket

print(bad_append(1), bad_append(2))

def good_append(x, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(x)
    return bucket

print(good_append(1), good_append(2))
```

## Expected Output

```text
1-2-3
1+2+5
(6, {'scale': 2})
[1, 2] [1, 2]
[1] [2]
```

## Explanation

`describe` requires `a` and `b` positionally and `sep` by keyword. `total` receives extras as a tuple and a dict. The mutable default list is shared across calls, so the second call sees the first call's item; the `None` sentinel pattern avoids this.

## Common Mistakes

- Using a mutable default value.
- Passing a positional-only parameter by name (`TypeError`).
- Placing a non-default parameter after a default one (`SyntaxError`).
- Forgetting `*` when unpacking a list into arguments.

## Best Practices

- Use `None` as a sentinel for mutable defaults.
- Use keyword-only parameters for optional flags to make calls readable.
- Add type annotations to public functions.

## Practice Exercises

1. Write `mean(*values)`.
2. Write a function with a keyword-only `reverse` flag.
3. Fix a function whose default list accumulates values.

## Related Topics

lambda_functions, type_annotations, mutability_and_immutability, unpacking
