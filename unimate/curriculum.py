"""Reviewed introductory-to-advanced topic graph and assessment bank."""
from dataclasses import dataclass

LEVELS = ("beginner", "intermediate", "advanced")


@dataclass(frozen=True)
class Topic:
    title: str
    level: str
    prerequisites: tuple
    questions: tuple
    exercise: str
    rubric: tuple


# Each objective item lists the correct option first. The quiz builder rotates
# its position before persisting the question and key.
TOPICS = {
    "python.values": Topic("Python values and variables", "beginner", (), (
        ("What is the type of 7?", "int", "str", "bool"),
        ("What is the type of '7'?", "str", "int", "float"),
        ("After x = 3; x = 5, what is x?", "5", "3", "8"),
    ), "Write an assignment that stores the text 42. Explain its type.",
        (("quoted value", ("quote", "string literal")), ("string type", ("str", "string")))),
    "python.lists": Topic("Python lists", "beginner", ("python.values",), (
        ("What is [10, 20][0]?", "10", "20", "IndexError"),
        ("What is len([4, 9])?", "2", "4", "9"),
        ("Which method adds one item to the end of a list?", "append", "pop", "sort"),
    ), "Write an expression to get the first item of a list. Explain why the index works.",
        (("first index", ("0", "zero")), ("indexing", ("index", "bracket")))),
    "python.functions": Topic("Python functions", "intermediate", ("python.values",), (
        ("What does a function with no return statement return?", "None", "0", "An empty string"),
        ("Which keyword sends a value back to the caller?", "return", "print", "def"),
        ("In def double(n): return n * 2, what is n?", "A parameter", "A module", "A return value"),
    ), "Write a function that doubles its argument and explain how the caller receives the result.",
        (("function input", ("parameter", "argument")), ("return value", ("return",)))),
    "python.dictionaries": Topic("Python dictionaries", "intermediate", ("python.lists",), (
        ("What is {'a': 7}['a']?", "7", "'a'", "KeyError"),
        ("What does {}.get('a') return?", "None", "KeyError", "'a'"),
        ("Which dictionary property must keys have?", "Hashability", "Sortability", "Being integers"),
    ), "Show how to read a missing key safely. Explain both the lookup and its fallback.",
        (("safe lookup", ("get",)), ("fallback", ("default", "none", "fallback")))),
    "python.iterators": Topic("Python iterators", "advanced", ("python.functions", "python.lists"), (
        ("Which function gets the next element from an iterator?", "next", "iter", "len"),
        ("What signals that an iterator is exhausted?", "StopIteration", "IndexError", "EOFError"),
        ("What does yield suspend?", "The generator's execution", "Every thread", "The caller forever"),
    ), "Sketch a generator that yields two values. Explain what exhaustion means.",
        (("lazy production", ("yield",)), ("exhaustion", ("stopiteration", "exhausted")))),
    "python.decorators": Topic("Python decorators", "advanced", ("python.functions",), (
        ("What is @trace above def f roughly equivalent to?", "f = trace(f)", "trace = f(trace)", "f = f(trace)"),
        ("When is the decorator applied?", "When the function is defined", "On every return", "Only on import errors"),
        ("What does functools.wraps help preserve?", "Function metadata", "All return values", "Local variable values"),
    ), "Describe a decorator that logs each call while preserving the wrapped function's result.",
        (("wrapper", ("wrap", "wrapper")), ("forwarded result", ("return", "result")))),
    "java.types": Topic("Java types", "beginner", (), (
        ("Which declaration stores a whole number in a primitive?", "int x = 3;", "String x = 3;", "boolean x = 3;"),
        ("What type holds true or false?", "boolean", "char", "int"),
        ("Which value is a String literal?", '"Java"', "'J'", "42"),
    ), "Declare a variable for a whole number and one for text. Explain the type choices.",
        (("whole number", ("int", "integer")), ("text", ("string",)))),
    "java.classes": Topic("Java classes and objects", "beginner", ("java.types",), (
        ("What does new Dog() create?", "An instance of Dog", "A subclass of Dog", "A package"),
        ("What shares the class name and has no return type?", "A constructor", "An instance field", "A package"),
        ("Which member can hold a different name for each object?", "An instance field", "A static field", "An import"),
    ), "Sketch a Dog class with a name and explain how creating two objects can give them different names.",
        (("instance data", ("instance", "field")), ("initialization", ("constructor", "new")))),
    "java.inheritance": Topic("Java inheritance", "intermediate", ("java.classes",), (
        ("Which declaration makes Dog a subclass of Animal?", "class Dog extends Animal", "class Dog implements Animal", "class Animal extends Dog"),
        ("In class Dog extends Animal, which type is the superclass?", "Animal", "Dog", "Neither"),
        ("Which call invokes the direct superclass constructor explicitly?", "super()", "this()", "new()"),
    ), "Sketch Animal and Dog so Dog inherits from Animal. Explain which class is the superclass and how Dog can customize an inherited method.",
        (("subclass declaration", ("extends",)), ("parent relationship", ("superclass", "parent", "base class")),
         ("custom behavior", ("override", "overrides", "overriding")))),
    "java.polymorphism": Topic("Java polymorphism", "intermediate", ("java.inheritance",), (
        ("Animal a = new Dog(); which overridden instance method is used by a.speak()?", "Dog.speak", "Animal.speak", "Neither method"),
        ("What does @Override let the compiler check?", "That the method overrides or implements an inherited method", "That fields are private", "That an overload runs faster"),
        ("What chooses the implementation of an overridden instance method?", "Runtime object type", "Variable name", "File name"),
    ), "Explain how a variable of type Animal can invoke Dog's implementation of speak.",
        (("actual object", ("runtime", "actual")), ("overridden method", ("override", "overridden")))),
    "java.generics": Topic("Java generics", "advanced", ("java.classes",), (
        ("What does List<String> constrain element references to?", "String", "int", "Any Object"),
        ("Can List<Integer> be assigned directly to List<Number>?", "No", "Yes", "Only when it is empty"),
        ("What wildcard permits reading a Number from the list?", "? extends Number", "? super Number", "No wildcard can do that"),
    ), "Explain why a List<Integer> is not a List<Number> and suggest a reference type that reads elements as Number.",
        (("invariance", ("invariant", "invariance", "unsafe")), ("upper bound", ("extends",)))),
    "java.generic_methods": Topic("Java bounded generic methods", "advanced", ("java.generics", "java.polymorphism"), (
        ("Which declares a type parameter bounded by Number?", "<T extends Number>", "<T super Number>", "<Number:T>"),
        ("Where does a method declare <T>?", "Before the return type", "After the method body", "Inside the argument list"),
        ("What operation is available on T when T extends Number?", "Calling intValue()", "Calling substring()", "Calling add()"),
    ), "Sketch a method that accepts a subtype of Number and explain what the bound lets it do.",
        (("bounded parameter", ("extends",)), ("operation from Number", ("intvalue", "doublevalue", "number method")))),
}


def prerequisites(topic):
    """Return transitive prerequisites in teaching order, without duplicates."""
    ordered = {}

    def visit(key):
        for parent in TOPICS[key].prerequisites:
            visit(parent)
            ordered[parent] = None

    visit(topic)
    return list(ordered)
