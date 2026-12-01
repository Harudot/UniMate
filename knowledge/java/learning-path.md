# Java learning path

## Java types and variables
`int count = 3;` stores a primitive whole number, and `boolean ready = true;` stores a truth value.
`String name = "Java";` holds a reference to a String. Double quotes delimit strings and single quotes delimit char literals.
A variable's declared type determines its allowed values and operations. Type alone does not tell you where storage is allocated.

## Java classes and objects
A class declares fields, constructors and methods. `new Dog("Fido")` creates an instance and calls a matching constructor.
An instance field belongs to a single object. A static field belongs to the class.
`class Dog { String name; Dog(String name) { this.name = name; } }` lets each object store its own name.

## Java polymorphism
`Animal a = new Dog();` is valid when Dog extends Animal. The declared reference type controls which members the compiler permits.
For an overridden instance method, the actual runtime object's type selects the implementation.
`@Override` asks the compiler to check that a method overrides or implements an inherited method.

## Java generics
`List<String>` restricts element references to String. Generic type arguments use reference types.
`List<Integer>` is not a subtype of `List<Number>`: otherwise a caller could insert a Double.
`List<? extends Number>` accepts either list and lets clients read elements as Number.
The wildcard prevents adding arbitrary non-null values through that reference. It does not make the list immutable.

## Java bounded generic methods
A generic method declares its type parameters before the return type.
`static <T extends Number> int asInt(T n) { return n.intValue(); }` bounds T to Number and exposes its methods.
The caller can pass an Integer or a Double, and the method always returns an int.
