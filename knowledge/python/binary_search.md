# Binary Search in Python

Language: Python
Version: Python 3.12
Difficulty: Intermediate
Category: Data Structures and Algorithms
Prerequisites: Lists, While loops, Big O notation
Source: https://docs.python.org/3.12/library/bisect.html, https://docs.python.org/3.12/tutorial/controlflow.html#for-statements
Verification: code example executed successfully before inclusion.

## Definition

Binary search finds a target in a sorted sequence by repeatedly halving the search range. It requires random access and sorted input.

## Core Concepts

### Invariant
The target, if present, lies within `[low, high]`. Each iteration compares the middle element and discards half of the range.

### Standard library
`bisect.bisect_left(a, x)` returns the leftmost insertion point; `bisect_right` returns the rightmost.

## Syntax

```python
def binary_search(a, target) -> int: ...  # returns index or -1
```

## Code Example

```python
import bisect

def binary_search(a, target):
    low, high = 0, len(a) - 1
    while low <= high:
        mid = (low + high) // 2
        if a[mid] == target:
            return mid
        if a[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1

data = [1, 3, 5, 7, 9, 11]
print(binary_search(data, 7))
print(binary_search(data, 4))
print(bisect.bisect_left(data, 4), bisect.bisect_right(data, 7))
```

## Expected Output

```text
3
-1
2 4
```

## Explanation

For target 7 the middle index is 2 (value 5), so the search continues in the right half and finds index 3. For 4 the range empties and -1 is returned. `bisect_left(data, 4)` gives 2, the position where 4 would be inserted.

## Common Mistakes

- Running binary search on unsorted data.
- Using `low < high` instead of `low <= high` and missing single-element ranges.
- Updating with `mid` instead of `mid + 1` / `mid - 1`, causing infinite loops.
- In languages with fixed-size integers, computing `(low + high) / 2` can overflow; Python integers do not overflow.

## Best Practices

- Prefer `bisect` for insertion points and sorted-list maintenance.
- State the loop invariant before writing the code.

## Time and Space Complexity

Time: O(log n). Space: O(1) iterative, O(log n) recursive. Sorting first costs O(n log n).

## Practice Exercises

1. Find the first occurrence of a duplicate value.
2. Search a rotated sorted array.
3. Compute the integer square root with binary search.

## Related Topics

linear_search, sorting_algorithms, big_o_notation
