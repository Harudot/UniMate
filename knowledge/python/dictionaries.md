# Python Dictionaries

Language: Python
Version: Python 3.12
Difficulty: Beginner
Category: 04 — Data Structures
Prerequisites: Lists, Mutability and Immutability
Source: https://docs.python.org/3.12/tutorial/datastructures.html#dictionaries, https://docs.python.org/3.12/library/stdtypes.html#mapping-types-dict
Verification: code example executed successfully before inclusion.

## Definition

A dictionary (`dict`) maps unique, hashable keys to values. Since Python 3.7 it preserves insertion order. It is implemented as a hash table.

## Core Concepts

### Access
`d[key]` raises `KeyError` if the key is missing. `d.get(key, default)` returns a default instead.

### Updating and merging
`d[key] = value` inserts or replaces. `d | other` creates a merged dict (Python 3.9+); `d |= other` updates in place.

### Iteration
`d.keys()`, `d.values()`, and `d.items()` return views.

### Counting and grouping
`setdefault` and `collections.defaultdict` simplify grouping; `collections.Counter` simplifies counting.

### Comprehensions
`{k: v for k, v in pairs}` builds a dictionary from an iterable.

## Code Example

```python
ages = {"ana": 20, "bo": 25}
ages["cy"] = 30
print(ages.get("dan", -1), ages["ana"])
merged = ages | {"bo": 26, "di": 22}
print(merged)
for name, age in merged.items():
    if age > 24:
        print(name, age)
lengths = {w: len(w) for w in ["apple", "fig", "kiwi"]}
print(lengths)
words = ["a", "bb", "cc", "d"]
groups = {}
for w in words:
    groups.setdefault(len(w), []).append(w)
print(groups)
try:
    ages["zed"]
except KeyError as e:
    print("KeyError:", e)
```

## Expected Output

```text
-1 20
{'ana': 20, 'bo': 26, 'cy': 30, 'di': 22}
bo 26
cy 30
{'apple': 5, 'fig': 3, 'kiwi': 4}
{1: ['a', 'd'], 2: ['bb', 'cc']}
KeyError: 'zed'
```

## Explanation

`get` avoids `KeyError`. The `|` operator returns a new dict where the right-hand values win on duplicate keys. `setdefault` creates the list the first time a length is seen.

## Common Mistakes

- Using a list as a key (`TypeError: unhashable type`).
- Modifying dict size while iterating over it (`RuntimeError`).
- Accessing a missing key with `[]` without handling `KeyError`.

## Best Practices

- Prefer `in`, `get`, or `defaultdict` over try/except for simple missing-key logic.
- Iterate with `.items()` rather than looking up each key.

## Time and Space Complexity

Lookup, insert, and delete are O(1) on average and O(n) in the worst case; iteration is O(n). Space is O(n).

## Practice Exercises

1. Count character frequencies in a string.
2. Invert a dictionary with unique values.
3. Group words by first letter.

## Related Topics

sets, hash_table, collections_module, mutability_and_immutability
