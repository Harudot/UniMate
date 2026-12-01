# Python Generators and yield

Language: Python
Version: Python 3.12
Difficulty: Intermediate
Category: 10 — Intermediate Python
Prerequisites: Function Parameters, Lists
Source: https://docs.python.org/3.12/tutorial/classes.html#generators, https://docs.python.org/3.12/reference/expressions.html#yield-expressions, https://docs.python.org/3.12/glossary.html#term-generator
Verification: code example executed successfully before inclusion.

## Definition

A generator is an iterator produced by a function containing `yield` or by a generator expression. It computes values lazily, one at a time, and keeps its local state between values.

## Core Concepts

### Lazy evaluation
Values are produced only when requested, so generators handle large or infinite sequences with constant memory.

### Single pass
A generator is exhausted after one iteration. Create a new one to iterate again.

### Generator expressions
`(x*x for x in range(5))` is the lazy counterpart of a list comprehension.

### yield from
`yield from iterable` delegates to another iterable or generator.

## Syntax

```python
def gen():
    yield value

squares = (x * x for x in iterable)
```

## Code Example

```python
def fibonacci(limit):
    a, b = 0, 1
    while a < limit:
        yield a
        a, b = b, a + b

gen = fibonacci(30)
print(next(gen), next(gen), next(gen))
print(list(gen))
print(list(gen))

def chain(*parts):
    for p in parts:
        yield from p

print(list(chain([1, 2], "ab")))
total = sum(x * x for x in range(1000))
print(total)
```

## Expected Output

```text
0 1 1
[2, 3, 5, 8, 13, 21]
[]
[1, 2, 'a', 'b']
332833500
```

## Explanation

`next(gen)` resumes the function until the next `yield`. After the first three values, `list(gen)` collects the rest; a second `list(gen)` is empty because the generator is exhausted. `yield from` flattens delegation.

## Common Mistakes

- Iterating a generator twice and getting nothing the second time.
- Using `return value` and expecting it as an iterated item; it becomes `StopIteration.value`.
- Converting a huge generator to a list and losing the memory advantage.

## Best Practices

- Use generators for streaming files, pipelines, and infinite sequences.
- Prefer a generator expression inside `sum`, `any`, `all`, and `max`.

## Time and Space Complexity

Memory is O(1) for the generator itself; time depends on the work performed per item.

## Practice Exercises

1. Write a generator that yields primes.
2. Read a large file line by line with a generator pipeline.
3. Implement `take(n, iterable)`.

## Related Topics

iterators, itertools, comprehensions, coroutines
