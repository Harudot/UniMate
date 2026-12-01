# Python Lists and Slicing

Language: Python
Version: Python 3.12
Difficulty: Beginner
Category: 04 — Data Structures
Prerequisites: Python Variables and Dynamic Typing, Mutability and Immutability
Source: https://docs.python.org/3.12/tutorial/datastructures.html#more-on-lists, https://docs.python.org/3.12/library/stdtypes.html#list, https://docs.python.org/3.12/tutorial/introduction.html#lists
Verification: code example executed successfully before inclusion.

## Definition

A Python list is an ordered, mutable sequence that can hold objects of any type. It is implemented as a dynamic array.

## Core Concepts

### Creation and indexing
Lists use square brackets. Indexing starts at 0; negative indexes count from the end.

### Slicing
`seq[start:stop:step]` returns a new list. `start` is inclusive, `stop` is exclusive. Out-of-range slice bounds are clipped instead of raising errors.

### Common methods
`append`, `extend`, `insert`, `remove`, `pop`, `index`, `count`, `sort`, `reverse`, `copy`, `clear`.

### sort vs sorted
`list.sort()` sorts in place and returns `None`. `sorted(iterable)` returns a new list.

## Syntax

```python
items = [1, 2, 3]
items[0]
items[1:3]
items[::-1]
items.append(4)
```

## Code Example

```python
nums = [5, 2, 9, 1]
nums.append(7)
nums.insert(0, 0)
print(nums)
print(nums[1:4], nums[-1], nums[::-1])
print(sorted(nums), nums)
result = nums.sort()
print(result, nums)
removed = nums.pop()
print(removed, nums)
squares = [n * n for n in nums if n % 2 == 1]
print(squares)
```

## Expected Output

```text
[0, 5, 2, 9, 1, 7]
[5, 2, 9] 7 [7, 1, 9, 2, 5, 0]
[0, 1, 2, 5, 7, 9] [0, 5, 2, 9, 1, 7]
None [0, 1, 2, 5, 7, 9]
9 [0, 1, 2, 5, 7]
[1, 25, 49]
```

## Explanation

`sorted(nums)` leaves `nums` unchanged, while `nums.sort()` mutates it and returns `None`. `pop()` removes and returns the last element. The comprehension keeps odd numbers and squares them.

## Common Mistakes

- Writing `nums = nums.sort()`, which sets `nums` to `None`.
- Modifying a list while iterating over it.
- Expecting slicing to raise `IndexError` for out-of-range bounds; indexing does, slicing does not.
- Creating nested lists with `[[0]*3]*3`, which repeats the same inner list.

## Best Practices

- Use list comprehensions for simple transformations.
- Use `collections.deque` when you frequently add or remove at the front.
- Use `enumerate` instead of `range(len(x))`.

## Time and Space Complexity

| Operation | Time |
|---|---|
| index `a[i]` | O(1) |
| `append` | O(1) amortized |
| `insert(0, x)` / `pop(0)` | O(n) |
| `x in a` | O(n) |
| `sort` | O(n log n) |
| slice | O(k) |

## Practice Exercises

1. Reverse a list without `reverse()`.
2. Remove duplicates while preserving order.
3. Build a 3x3 grid of zeros correctly.

## Related Topics

tuples, list_comprehensions, deque, mutability_and_immutability
