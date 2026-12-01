# Java inheritance

`class Dog extends Animal` makes Dog the subclass and Animal its direct superclass.
An inheritance relationship should represent an "is a" relationship: a Dog is an Animal.
A Java class extends at most one direct superclass and may implement multiple interfaces.
A subclass can use accessible superclass members. Private members are not inherited.
Constructors are not inherited. Use `super(arguments)` to call an accessible superclass constructor
explicitly. When no explicit constructor invocation is supplied, the compiler attempts an implicit
no-argument superclass constructor call.

```java
class Animal {
    String speak() { return "sound"; }
}

class Dog extends Animal {
    @Override
    String speak() { return "woof"; }
}
```

In this example, Animal is the superclass and Dog overrides an instance method.
`Animal pet = new Dog();` is valid, and `pet.speak()` returns "woof" because the runtime object is a Dog.
The `@Override` annotation lets the compiler check that the method actually overrides an inherited declaration.

Practice: start by sketching a plain class and constructing two instances. Then add the Animal/Dog
inheritance relationship and predict what happens when an Animal reference holds a Dog.
