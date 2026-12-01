# Binary Search in Java

Language: Java
Version: Java 21
Difficulty: Intermediate
Category: Data Structures and Algorithms
Prerequisites: Arrays, While loops, Big O notation
Source: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html#binarySearch(int%5B%5D,int), https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html
Verification: code example executed successfully before inclusion.

## Definition

Binary search finds a target in a sorted array by repeatedly halving the search range. It requires sorted input and random access.

## Core Concepts

### Invariant
If the target exists, it lies in `[low, high]`.

### Overflow-safe midpoint
Use `low + (high - low) / 2`; `(low + high) / 2` can overflow `int`.

### Library support
`Arrays.binarySearch(array, key)` returns the index if found, otherwise `-(insertionPoint) - 1`. Results for duplicates are unspecified.

## Syntax

```java
static int binarySearch(int[] a, int target)  // index or -1
```

## Code Example

```java
import java.util.Arrays;

public class Main {
    static int binarySearch(int[] a, int target) {
        int low = 0, high = a.length - 1;
        while (low <= high) {
            int mid = low + (high - low) / 2;
            if (a[mid] == target) return mid;
            if (a[mid] < target) low = mid + 1;
            else high = mid - 1;
        }
        return -1;
    }

    public static void main(String[] args) {
        int[] data = {1, 3, 5, 7, 9, 11};
        System.out.println(binarySearch(data, 7));
        System.out.println(binarySearch(data, 4));
        System.out.println(Arrays.binarySearch(data, 9));
        System.out.println(Arrays.binarySearch(data, 4));
    }
}
```

## Expected Output

```text
3
-1
4
-3
```

## Explanation

`Arrays.binarySearch(data, 4)` returns -3 because 4 would be inserted at index 2: `-(2) - 1 = -3`.

## Common Mistakes

- Searching an unsorted array.
- Using `(low + high) / 2` on very large arrays.
- Assuming `Arrays.binarySearch` returns -1 when the key is absent.
- Updating bounds without `+1` / `-1`, causing an infinite loop.

## Best Practices

- Use the library method unless you need custom behavior such as first or last occurrence.
- State the loop invariant before coding.

## Time and Space Complexity

Time: O(log n). Space: O(1) iterative.

## Practice Exercises

1. Find the first index of a duplicated value.
2. Compute the integer square root of n.
3. Search a rotated sorted array.

## Related Topics

linear_search, arrays, sorting_algorithms
