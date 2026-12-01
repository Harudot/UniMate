# Python match-case Structural Pattern Matching

Language: Python
Version: Python 3.12
Difficulty: Intermediate
Category: 03 — Control Flow
Prerequisites: If statements, Tuples, Dictionaries
Source: https://docs.python.org/3.12/tutorial/controlflow.html#match-statements, https://docs.python.org/3.12/reference/compound_stmts.html#the-match-statement
Verification: code example executed successfully before inclusion.

## Definition

The `match` statement (Python 3.10+) compares a subject against patterns and runs the first matching `case`. Patterns can match literals, sequences, mappings, class instances, and capture variables.

## Core Concepts

### Pattern kinds
Literal, capture, wildcard `_`, sequence `[a, b, *rest]`, mapping `{"k": v}`, class `Point(x=0, y=0)`, and OR patterns `1 | 2`.

### Guards
`case pattern if condition:` adds a boolean test.

### Not a C-style switch
Names in patterns capture values rather than compare to variables; use dotted names or literals for comparisons.

## Syntax

```python
match subject:
    case pattern:
        ...
    case _:
        ...
```

## Code Example

```python
def describe(value):
    match value:
        case 0:
            return "zero"
        case int(n) if n < 0:
            return f"negative {n}"
        case [x, y]:
            return f"pair {x},{y}"
        case [first, *rest]:
            return f"list starting {first} with {len(rest)} more"
        case {"type": "circle", "r": r}:
            return f"circle radius {r}"
        case str() as s:
            return f"text {s}"
        case _:
            return "other"

for item in [0, -5, [1, 2], [1, 2, 3, 4], {"type": "circle", "r": 2}, "hey", 3.5]:
    print(describe(item))
```

## Expected Output

```text
zero
negative -5
pair 1,2
list starting 1 with 3 more
circle radius 2
text hey
other
```

## Explanation

Cases are tried top to bottom. `[x, y]` is tested before `[first, *rest]`, so two-element lists match the first. The mapping pattern ignores extra keys. `_` matches anything.

## Common Mistakes

- Expecting a bare name in a pattern to compare against an existing variable.
- Placing `case _` before other cases, which hides them.
- Using Python older than 3.10.

## Best Practices

- Use `match` for structured data and parsing commands; use `if/elif` for simple conditions.
- Always include a wildcard case when inputs are not guaranteed.

## Practice Exercises

1. Parse commands like `['move', 3, 4]` and `['quit']`.
2. Match nested dictionaries from JSON data.

## Related Topics

if_statements, dataclasses, tuples, unpacking
