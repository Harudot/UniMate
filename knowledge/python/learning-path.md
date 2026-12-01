# Python learning path

## Python values and variables
Assignment binds a name to an object. `x = 7` binds an int, and `x = "7"` rebinds the name to a str.
`True` and `False` are boolean values.

## Python lists
`items = [10, 20]` creates a mutable sequence. `items[0]` reads its first element and
`len(items)` returns its length. `items.append(30)` changes the same list in place by adding one item at the end and returns None.

## Python functions
`def double(n): return n * 2` introduces a parameter named n. Calling `double(3)` supplies
an argument and produces 6. A function that finishes without returning a value returns None.

## Python dictionaries
`scores = {"Ada": 7}` maps a hashable key to a value. `scores["Ada"]` returns 7,
and direct indexing of a missing key raises KeyError. `scores.get("Sam", 0)` returns its default for a missing key.

## Python iterators and generators
`iter([10, 20])` returns an iterator. `next(iterator)` produces one value and raises StopIteration
when exhausted. A generator function uses `yield` to produce a value and suspend its own execution
until the next request. Example: `def two(): yield 10; yield 20`.

## Python decorators
`@trace` on a function definition applies roughly `f = trace(f)` at definition time.
A wrapper can log arguments and return the result of calling the original function.
`functools.wraps` helps preserve metadata such as the function name and documentation.
