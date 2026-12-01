# Java exception handling

Official reference: https://docs.oracle.com/javase/tutorial/essential/exceptions/

Use try around an operation that can fail and catch to handle a specific exception type. A finally block runs when control leaves the try statement in normal execution, including when an exception propagates. A checked exception must be caught or declared by the method. A RuntimeException is unchecked. Try-with-resources closes AutoCloseable resources even if reading fails.

Practice: Parse an integer with Integer.parseInt, catch NumberFormatException and show a clear message for invalid input.
