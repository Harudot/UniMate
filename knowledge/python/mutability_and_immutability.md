# Python Mutability and Immutability

Language: Python
Version: Python 3.12
Difficulty: Beginner
Category: 02 — Data Types and Operators
Prerequisites: Python Variables and Dynamic Typing
Source: https://docs.python.org/3.12/reference/datamodel.html#objects-values-and-types, https://docs.python.org/3.12/library/stdtypes.html
Verification: code example executed successfully before inclusion.

## Definition

A mutable object can change its contents after creation; an immutable object cannot. Lists, dicts, and sets are mutable. int, float, bool, str, tuple, frozenset, and bytes are immutable.

## Core Concepts

### Aliasing
Two names bound to one mutable object see each other's changes, because both refer to the same object.

### Immutable "changes"
Operations on immutable objects create new objects. `s += "x"` rebinds `s` to a new string.

### Tuples
A tuple cannot be resized or reassigned by index, but a mutable object stored inside a tuple can still be modified.

### Hashability
Immutable built-ins are generally hashable and usable as dict keys; lists are not.

## Code Example

```python
a = [1, 2, 3]
b = a
b.append(4)
print(a, a is b)

c = a.copy()
c.append(5)
print(a, c)

s = "hi"
print(id(s) == id(s + "!"))

t = (1, [2, 3])
t[1].append(4)
print(t)

try:
    t[0] = 9
except TypeError as e:
    print("TypeError:", e)
```

## Expected Output

```text
[1, 2, 3, 4] True
[1, 2, 3, 4] [1, 2, 3, 4, 5]
False
(1, [2, 3, 4])
TypeError: 'tuple' object does not support item assignment
```

## Explanation

`b = a` creates an alias, so appending through `b` changes `a`. `copy()` creates a new list. Concatenation produces a new string with a different identity. The list inside the tuple is mutable even though the tuple is not.

## Common Mistakes

- Believing assignment copies a list.
- Using a mutable default argument such as `def f(x=[])`.
- Expecting `t[0] = 9` to work on a tuple.
- Using `copy()` on nested lists and expecting a deep copy; use `copy.deepcopy`.

## Best Practices

- Use `list(x)`, `x.copy()`, or `x[:]` for shallow copies and `copy.deepcopy` for nested data.
- Prefer immutable types for dictionary keys and constants.

## Practice Exercises

1. Show how aliasing causes a surprising bug in a function that modifies its list argument.
2. Create a shallow and a deep copy of `[[1], [2]]` and demonstrate the difference.

## Related Topics

lists, tuples, function_parameters, object_references
