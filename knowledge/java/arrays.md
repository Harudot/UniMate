# Java arrays and enhanced for loops

Official reference: https://docs.oracle.com/javase/tutorial/java/nutsandbolts/arrays.html

A Java array has a fixed length after creation. Access elements by zero-based index. The length field reports element count, for example values.length. Indexing outside the valid range throws ArrayIndexOutOfBoundsException. An enhanced for loop such as for (int value : values) visits each element. Count even integers by checking value % 2 == 0 and incrementing a counter.

Practice: For int[] values = {4, 7, 2, 9, 6}, predict the count of even numbers. Check the empty-array case as well.
