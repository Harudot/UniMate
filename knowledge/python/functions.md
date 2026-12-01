# Python functions and testing

Official reference: https://docs.python.org/3/tutorial/controlflow.html#defining-functions

Define a function with def. Parameters receive inputs and return sends a value to the caller. A function that reaches its end without an explicit return returns None. print displays output and returns None. Keep calculation separate from display so callers and tests can use the value. In unittest, assertEqual(actual, expected) checks equality. Include an empty input and an ordinary input.

Practice: Write count_even(numbers), then test that an empty list returns 0 and [1, 2, 4] returns 2.
