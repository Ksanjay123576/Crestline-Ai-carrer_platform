from ._extra_questions import Q


def _q(difficulty, topic, text, correct, wrong, explanation):
    return Q(difficulty, topic, text, [correct * 1 if False else correct] + list(wrong), explanation)


def _rows(difficulty, topic, items):
    return [
        Q(difficulty, topic, text, [correct, *wrong], explanation)
        for text, correct, wrong, explanation in items
    ]


# ---------------------------------------------------------------------------
# Python Fundamentals
# ---------------------------------------------------------------------------
_python_fundamentals = []

_python_fundamentals += [
    Q(
        "easy",
        "Data types and operators",
        f"What is the result of {a} // {b} in Python 3?",
        [str(a // b), str(a // b + 1), str(a // b - 1), f"{a / b:.1f}"],
        f"// is floor division: {a} divided by {b} is {a / b:.2f}, floored to {a // b}.",
    )
    for a, b in [(17, 5), (23, 4), (29, 6), (41, 8), (37, 9)]
]

_python_fundamentals += [
    Q(
        "easy",
        "Data types and operators",
        f"What is the remainder of {a} % {b} in Python?",
        [str(a % b), *[str(value) for value in wrong_values]],
        f"% returns the remainder after division: {a} = {b} x {a // b} + {a % b}.",
    )
    for a, b, wrong_values in [
        (26, 4, [3, 1, 6]),
        (44, 7, [3, 1, 6]),
        (53, 8, [6, 4, 3]),
        (67, 9, [5, 3, 7]),
        (58, 7, [3, 1, 8]),
    ]
]

_python_fundamentals += [
    Q(
        "easy",
        "Strings, lists and dictionaries",
        f'What does len("{word}") return?',
        [str(len(word)), str(len(word) - 1), str(len(word) + 1), str(len(word) + 2)],
        f'len() counts every character in the string "{word}", giving {len(word)}.',
    )
    for word in ["mango", "monitor", "keyboard", "pen", "notebook"]
]

for _values, _index in [
    (["red", "green", "blue", "black"], 2),
    ([10, 20, 30, 40], 1),
    (["a", "b", "c", "d"], 3),
    (["north", "south", "east", "west"], 0),
    (["cat", "dog", "bird", "fish"], 2),
]:
    _shown = "[" + ", ".join(repr(value) for value in _values) + "]"
    _right = repr(_values[_index])
    _wrongs = [
        repr(value) for index, value in enumerate(_values)
        if index != _index
    ]
    _python_fundamentals.append(Q(
        "easy",
        "Strings, lists and dictionaries",
        f"What does {_shown}[{_index}] return?",
        [_right, *_wrongs],
        f"List indexes start at 0, so index {_index} is the {_index + 1}th item: {_right}.",
    ))

_python_fundamentals += _rows("easy", "Control flow and functions", [
    ("What value does range(3) start from by default?", "0",
     ["1", "2", "3"],
     "With only a stop argument, range starts at 0 and stops before the given value."),
    ("Which symbol starts a single-line comment in Python?", "#",
     ["//", "/*", "--"],
     "Everything after # on a line is ignored by Python."),
    ("What does the print() function do?", "Displays output to the console",
     ["Reads input from the user", "Deletes a variable", "Creates a new file"],
     "print() shows its arguments as text in the console or output stream."),
    ("Which built-in collection keeps insertion order and allows duplicates?", "list",
     ["set", "dict", "frozenset"],
     "A list is ordered and may contain the same value multiple times."),
    ("Which operator checks that two values are not equal?", "!=",
     ["==", "<>", "not="],
     "!= returns True when the two operands have different values."),
])

_python_fundamentals += _rows("medium", "Strings, lists and dictionaries", [
    ("What does nums = [1, 2]; nums.append([3, 4]); len(nums) return?", "3",
     ["4", "2", "5"],
     "append() adds its argument as one single element, so the inner list counts as one item."),
    ("What does nums = [1, 2]; nums.extend([3, 4]); len(nums) return?", "4",
     ["2", "3", "5"],
     "extend() adds each item from the iterable separately, producing [1, 2, 3, 4]."),
    ("What is nums after nums = [1, 2, 3]; nums.insert(1, 9)?", "[1, 9, 2, 3]",
     ["[9, 1, 2, 3]", "[1, 2, 9, 3]", "[1, 2, 3, 9]"],
     "insert(1, 9) puts 9 at index 1 and shifts the later items right."),
    ("What is nums after nums = [4, 5, 6]; nums.pop(0)?", "[5, 6]",
     ["[4, 5]", "[6]", "[4, 6]"],
     "pop(0) removes and returns the item at index 0, which is 4."),
    ("What is nums after nums = [1, 2, 3]; nums.remove(2)?", "[1, 3]",
     ["[2, 3]", "[1, 2]", "[1]"],
     "remove(2) deletes the first item whose value is 2."),
])

_python_fundamentals += _rows("medium", "Strings, lists and dictionaries", [
    ("What does d = {'a': 1}; d['b'] = 2; len(d) return?", "2",
     ["1", "3", "0"],
     "Assigning to d['b'] adds a second key, so the dictionary has two entries."),
    ("What does d = {'x': 10}; d.get('y', 5) return?", "5",
     ["10", "None", "KeyError"],
     "get() returns the supplied default 5 when the key 'y' is absent."),
    ("What does list({'a': 1, 'b': 2}.keys()) return?", "['a', 'b']",
     ["[1, 2]", "('a', 'b')", "{'a', 'b'}"],
     "Dictionaries preserve insertion order, so keys() lists 'a' then 'b'."),
    ("What does d = {'a': 1}; d['a'] += 4; d['a'] return?", "5",
     ["1", "4", "14"],
     "The augmented assignment adds 4 to the existing value 1, storing 5."),
    ("What does d = {'a': 1, 'b': 2}; 'a' in d return?", "True",
     ["False", "1", "KeyError"],
     "The in operator checks dictionary keys, and 'a' is present."),
])

for _stop in [5, 6, 7, 8, 9]:
    _total = sum(range(1, _stop))
    _python_fundamentals.append(Q(
        "medium",
        "Control flow and functions",
        f"What is total after:\n\ntotal = 0\nfor i in range(1, {_stop}):\n    total += i",
        [str(_total), str(_total + 1), str(_total - 1), str(_stop * _stop)],
        f"range(1, {_stop}) gives 1 through {_stop - 1}, whose sum is {_total}.",
    ))

_python_fundamentals += _rows("medium", "Control flow and functions", [
    ("What does a variable created inside a function belong to?", "The function's local scope",
     ["Every module in the program", "Only the first function call", "The global scope automatically"],
     "Names assigned inside a function are local unless declared global."),
    ("What does a return statement do?", "Sends a value back to the caller and exits the function",
     ["Prints a value to the console", "Deletes the function", "Starts the function again"],
     "return hands a result back to the code that called the function and stops further execution in it."),
    ("How do you pass a default value for parameter name in a function?", "def greet(name='Guest'):",
     ["def greet(name: 'Guest'):", "def greet(name == 'Guest'):", "def greet('Guest'=name):"],
     "An equals sign after the parameter name sets its default value."),
    ("How can you call greet(name='Asha')?", "Using a keyword argument",
     ["Using a positional argument only", "Using a global variable", "Using a decorator only"],
     "name='Asha' names the parameter explicitly, which is a keyword argument."),
    ("What happens if a function reaches the end without a return statement?", "It returns None",
     ["It raises SyntaxError", "It returns 0", "It repeats the last line"],
     "Functions with no executed return automatically give back None."),
])

_python_fundamentals += _rows("medium", "Data types and operators", [
    ("What is the result of bool([])?", "False",
     ["True", "None", "TypeError"],
     "An empty list is falsy, so bool([]) is False."),
    ("What does type(5 / 2) return?", "<class 'float'>",
     ["<class 'int'>", "<class 'str'>", "<class 'complex'>"],
     "The / operator always produces a float in Python 3."),
    ("What does 2 ** 3 ** 2 evaluate to?", "512",
     ["64", "36", "12"],
     "Exponentiation is right-associative, so it is 2 ** (3 ** 2) = 2 ** 9 = 512."),
    ("What does [1, 2] * 2 produce?", "[1, 2, 1, 2]",
     ["[2, 4]", "[[1, 2], [1, 2]]", "[1, 2, 2]"],
     "Multiplying a list repeats its elements, giving [1, 2, 1, 2]."),
    ("Which value is falsy in Python?", "0",
     ["'0'", "[0]", "(0,)"],
     "The number 0 is falsy; non-empty strings and containers are truthy."),
])

_python_fundamentals += _rows("hard", "Strings, lists and dictionaries", [
    ("What does 'abcdef'[::2] return?", "ace",
     ["abcdef", "bdf", "fdb"],
     "A step of 2 takes every second character starting from index 0."),
    ("What does 'abcdef'[::-1] return?", "fedcba",
     ["abcdef", "ace", "fdbeca"],
     "A negative step walks the string backwards, reversing it."),
    ("What does 'python'[1:5:2] return?", "yh",
     ["yt", "yo", "tho"],
     "Slice 1:5 selects y, t, h, o; taking every second character gives y and h."),
    ("What does 'abcdef'[-2:] return?", "ef",
     ["ab", "de", "f"],
     "A start of -2 means the second-last character, and the slice runs to the end."),
    ("What does 'abcdef'[1:-1] return?", "bcde",
     ["bcdef", "abcde", "bcde f"],
     "The slice starts at index 1 and stops before the last character, giving bcde."),
])

_python_fundamentals += _rows("hard", "Control flow and functions", [
    ("What is [x * 2 for x in range(3)]?", "[0, 2, 4]",
     ["[2, 4, 6]", "[0, 1, 2]", "[1, 2, 3]"],
     "range(3) gives 0, 1, 2, and each value is doubled in the new list."),
    ("What is [x for x in range(6) if x % 2 == 0]?", "[0, 2, 4]",
     ["[1, 3, 5]", "[0, 1, 2, 3, 4, 5]", "[2, 4, 6]"],
     "The condition keeps only even numbers from 0 through 5."),
    ("What is [x + 1 for x in [1, 2, 3]]?", "[2, 3, 4]",
     ["[1, 2, 3]", "[1, 2, 3, 4]", "[2, 4, 6]"],
     "Each value in the original list is increased by 1."),
    ("What is [ch for ch in 'hello' if ch in 'aeiou']?", "['e', 'o']",
     ["['h', 'l', 'l']", "['a', 'e', 'i', 'o', 'u']", "['h', 'e', 'l', 'l', 'o']"],
     "Only the vowels e and o from 'hello' pass the membership test."),
    ("What is {x: x * x for x in range(3)}?", "{0: 0, 1: 1, 2: 4}",
     ["{0: 0, 1: 1, 2: 2}", "[0, 1, 4]", "{0, 1, 4}"],
     "A dictionary comprehension maps each number to its square."),
])

_python_fundamentals += _rows("hard", "Strings, lists and dictionaries", [
    ("What does a = [1, 2]; b = a; b += [3]; print(a) display?", "[1, 2, 3]",
     ["[1, 2]", "[3]", "None"],
     "b points to the same list as a, so changing b changes a as well."),
    ("What does a = [1, 2]; b = a[:]; b.append(3); len(a) return?", "2",
     ["3", "1", "0"],
     "a[:] makes a copy, so appending to b leaves the original a with two items."),
    ("After x, y = 1, 2 and x, y = y, x, what is x?", "2",
     ["1", "None", "A tuple (2, 1)"],
     "Parallel assignment evaluates the right side first, swapping the values."),
    ("What does len({1, 1, 2, 2, 3}) return?", "3",
     ["6", "2", "5"],
     "A set stores each distinct value only once, giving {1, 2, 3}."),
    ("What does sorted([3, 1, 2]) return?", "[1, 2, 3]",
     ["[3, 2, 1]", "None", "[1, 3, 2]"],
     "sorted() returns a new ascending list and leaves the original alone."),
    ("What does 3 > 2 > 1 evaluate to?", "True",
     ["False", "TypeError", "1"],
     "Python chains comparisons, so it checks 3 > 2 and 2 > 1."),
    ("What does 0 or 'fallback' evaluate to?", "fallback",
     ["0", "True", "None"],
     "or returns its second operand when the first operand is falsy."),
    ("What does '5' + str(3) produce?", "53",
     ["8", "TypeError", "'5' + 3"],
     "str(3) is '3', so the + operator concatenates the two strings to give '53'."),
    ("What does list(enumerate([10, 20])) return?", "[(0, 10), (1, 20)]",
     ["[10, 20]", "[(1, 10), (2, 20)]", "{0: 10, 1: 20}"],
     "enumerate() pairs each item with its zero-based index."),
    ("What does bool('False') return?", "True",
     ["False", "None", "TypeError"],
     "Any non-empty string is truthy, even the string 'False'."),
])

_python_fundamentals += _rows("hard", "Control flow and functions", [
    ("What is list(range(2, 10, 2))?", "[2, 4, 6, 8]",
     ["[2, 4, 6, 8, 10]", "[0, 2, 4, 6, 8]", "[2, 3, 4, 5]"],
     "range(2, 10, 2) starts at 2, stops before 10 and steps by 2."),
    ("What is list(range(5, 0, -1))?", "[5, 4, 3, 2, 1]",
     ["[5, 4, 3, 2, 1, 0]", "[1, 2, 3, 4, 5]", "[5, 4, 3, 2]"],
     "A negative step counts down from 5 and stops before 0."),
    ("What is list(range(3, 12, 3))?", "[3, 6, 9]",
     ["[3, 6, 9, 12]", "[0, 3, 6, 9, 12]", "[3, 6, 9, 12, 15]"],
     "range(3, 12, 3) starts at 3 and stops before 12, giving 3, 6 and 9."),
    ("What is list(range(0, 5, 2))?", "[0, 2, 4]",
     ["[0, 2, 4, 6]", "[2, 4]", "[0, 1, 2, 3, 4]"],
     "The sequence starts at 0, adds 2 each time and stops before 5."),
    ("What is list(range(10, 4, -2))?", "[10, 8, 6]",
     ["[10, 8, 6, 4]", "[4, 6, 8, 10]", "[10, 9, 8, 7, 6]"],
     "Counting down by 2 from 10 stops before reaching 4, giving 10, 8 and 6."),
])


# ---------------------------------------------------------------------------
# Python Intermediate
# ---------------------------------------------------------------------------
_python_intermediate = []

_python_intermediate += _rows("easy", "Core language", [
    ("What does len() return when called on a string?", "The number of characters in the string",
     ["The number of words in the string", "The last character of the string", "The memory size in bytes"],
     "len() counts characters, including spaces and punctuation."),
    ("Which syntax imports only the sqrt name from the math module?", "from math import sqrt",
     ["import sqrt from math", "include math.sqrt", "using math.sqrt"],
     "from module import name brings a single attribute into the current namespace."),
    ("In Python, what is a module?", "A file containing Python code that can be imported",
     ["A keyword for creating loops", "A type of database", "A visual window only"],
     "Any .py file can act as a module exposing functions, classes and variables."),
    ("Which expression creates an empty set?", "set()",
     ["{}", "[]", "()"],
     "{} creates an empty dictionary; set() is the way to make an empty set."),
    ("What does the pass statement do?", "Nothing; it acts as a placeholder",
     ["Skips the rest of the loop", "Raises an exception", "Stops the program"],
     "pass is a syntactically valid statement that performs no action."),
    ("Which operator checks whether an item is present in a sequence?", "in",
     ["is", "of", "has"],
     "The in operator tests membership, for example 'a' in 'cat'."),
    ("What is list(range(3))?", "[0, 1, 2]",
     ["[1, 2, 3]", "[0, 1, 2, 3]", "[3]"],
     "range(3) starts at 0 and stops before 3."),
    ("Which built-in function returns the type of an object?", "type()",
     ["kind()", "class()", "typeof()"],
     "type(value) returns the class object representing the value's type."),
    ("What does the not operator do?", "Reverses a boolean truth value",
     ["Multiplies two numbers", "Checks membership", "Deletes a variable"],
     "not True is False and not False is True."),
])

_python_intermediate += _rows("easy", "Functions and classes", [
    ("Which keyword begins a class definition?", "class",
     ["object", "struct", "defclass"],
     "Python classes are declared with class ClassName:."),
    ("What is a docstring?", "A string that documents a module, class or function",
     ["A comment starting with #", "A type of exception", "A built-in function"],
     "Docstrings appear as the first string literal in a definition and are stored in __doc__."),
    ("How do you call a function named greet that takes no arguments?", "greet()",
     ["call greet", "greet", "greet[]"],
     "Function calls use parentheses after the function name."),
    ("What does self refer to inside an instance method?", "The current object instance",
     ["The parent class only", "The module namespace", "The last created function"],
     "self is the conventional name for the instance passed to a method."),
    ("Which method runs automatically when an object is created?", "__init__",
     ["__new__ only", "__start__", "__create__"],
     "__init__ initializes the new instance after it has been created."),
    ("What is the purpose of a default parameter value?", "It lets the caller omit that argument",
     ["It makes the parameter private", "It converts the argument to a string", "It hides the function from imports"],
     "def greet(name='Guest') can be called as greet() or greet('Asha')."),
    ("Can a function return more than one value using return a, b?", "Yes, as a tuple",
     ["No, only one value is allowed", "Yes, as a list automatically", "Only if the values are numbers"],
     "Writing return a, b returns the single tuple (a, b)."),
    ("What is the difference between a parameter and an argument?", "A parameter is the name in the definition; an argument is the value passed",
     ["They are always identical", "A parameter is only used in classes", "An argument is always a string"],
     "Parameters receive the argument values supplied at call time."),
])

_python_intermediate += _rows("easy", "Errors and files", [
    ("Which exception is raised when dividing a number by zero?", "ZeroDivisionError",
     ["ValueError", "NameError", "IndexError"],
     "Python raises ZeroDivisionError for division or modulo by zero."),
    ("Which block always runs whether or not an exception occurred?", "finally",
     ["except", "else", "catch"],
     "finally runs during cleanup on both success and failure."),
    ("Which mode opens a file for reading text only?", "'r'",
     ["'w'", "'a'", "'x'"],
     "Mode 'r' opens an existing file for reading and is the default."),
    ("Which mode opens a file for writing and clears existing contents?", "'w'",
     ["'r'", "'a'", "'r+'"],
     "Mode 'w' truncates the file if it already exists."),
    ("Which statement is used to catch an exception in Python?", "try ... except",
     ["if ... else", "switch ... case", "begin ... rescue"],
     "Code that may fail goes in try and handling goes in except."),
    ("What is a syntax error?", "Code that breaks Python's grammar rules and cannot be parsed",
     ["An error only when a number is zero", "A warning that never stops execution", "A missing database connection"],
     "Syntax errors are detected while parsing, before the code runs."),
    ("Which built-in function opens a file?", "open()",
     ["file()", "read()", "load()"],
     "open(path, mode) returns a file object you can read or write."),
    ("What is the safest way to make sure a file is closed?", "Use a with statement",
     ["Call print() after reading", "Store the path in a variable", "Use a while loop"],
     "A with block closes the file automatically even if an exception occurs."),
])

_python_intermediate += _rows("medium", "Core language", [
    ("What does '-'.join(['a', 'b', 'c']) return?", "a-b-c",
     ["['a-b-c']", "a,b,c", "abc"],
     "join() puts the separator string between each item of the iterable."),
    ("What does {**{'a': 1}, **{'b': 2}} produce?", "{'a': 1, 'b': 2}",
     ["{'a': 1, 'b': 2, 'a': 1}", "['a', 'b']", "A TypeError because dictionaries cannot be unpacked"],
     "Dictionary unpacking merges the key-value pairs into a new dictionary inside the literal."),
    ("What does list(reversed([1, 2, 3])) return?", "[3, 2, 1]",
     ["[1, 2, 3]", "[1, 3, 2]", "reversed([1, 2, 3])"],
     "reversed() yields items in reverse order, and list() materializes them."),
    ("What does all([True, True, False]) return?", "False",
     ["True", "0", "None"],
     "all() requires every item to be truthy; one False makes it False."),
    ("What does the with statement guarantee?", "Cleanup runs when the block exits, even on errors",
     ["The block cannot raise exceptions", "The program exits after the block", "Variables are deleted at the end"],
     "Context managers release resources through their __exit__ method."),
    ("What does **kwargs collect in a function definition?", "Extra keyword arguments as a dictionary",
     ["Extra positional arguments as a tuple", "Only string arguments", "Default values for all parameters"],
     "The **kwargs parameter gathers surplus keyword arguments into a dictionary keyed by argument name."),
    ("Which special method controls an object's truth value in Python 3?", "__bool__",
     ["__len__", "__truth__", "__nonzero__"],
     "bool(obj) calls obj.__bool__(); if it is not defined Python falls back to __len__."),
    ("What does enumerate(['a', 'b']) produce when iterated?", "(0, 'a') then (1, 'b')",
     ["'a0' then 'b1'", "0 then 1 only", "('a', 0) then ('b', 1)"],
     "enumerate() yields index and item pairs with indexes starting at 0."),
])

_python_intermediate += _rows("medium", "Functions and classes", [
    ("How does a class attribute differ from an instance attribute?", "A class attribute is shared by instances; an instance attribute belongs to one object",
     ["Instance attributes are shared by every class", "Class attributes cannot be read", "They are exactly the same thing"],
     "Attributes set on self belong to that object; attributes defined on the class are shared."),
    ("Which special method returns a readable string for an object?", "__str__",
     ["__read__", "__text__", "__print__"],
     "str(obj) and print(obj) use the result of __str__."),
    ("What does inheritance let a class do?", "Reuse and extend another class's behaviour",
     ["Run without any methods", "Prevent all objects from being created", "Turn methods into modules"],
     "A subclass inherits attributes and methods from its parent class."),
    ("What does a @staticmethod receive automatically?", "Nothing; it has no automatic self or cls argument",
     ["Only self", "Only cls", "A new instance"],
     "Static methods behave like plain functions stored on the class."),
    ("What does a @classmethod receive as its first argument?", "The class itself, usually named cls",
     ["The current instance, named self", "A module object", "No arguments at all"],
     "Class methods receive the class, which makes them useful for alternative constructors."),
    ("What does the @property decorator allow?", "Calling a method as if it were an attribute",
     ["Deleting a class automatically", "Making a method private", "Running code at import time only"],
     "Properties compute values on access while keeping attribute-style syntax."),
    ("What does super() refer to in a subclass method?", "The next class in the method resolution order",
     ["The newest object ever created", "A global constant", "The base object of the whole program"],
     "super() lets a subclass call parent implementations cleanly."),
    ("What is a lambda function?", "A small anonymous function written in one expression",
     ["A class with one method", "A loop that never ends", "A type of import statement"],
     "lambda args: expression creates a function object without a def statement."),
])

_python_intermediate += _rows("medium", "Errors and files", [
    ("Which exception does int('abc') raise?", "ValueError",
     ["TypeError", "KeyError", "IndexError"],
     "The string is the right type but cannot be parsed as an integer, so ValueError is raised."),
    ("Which exception is raised by d['missing'] on a dictionary without that key?", "KeyError",
     ["IndexError", "AttributeError", "ValueError"],
     "Dictionary lookups raise KeyError when the key is absent; use get() to avoid it."),
    ("Which exception is raised when opening a file path that does not exist in read mode?", "FileNotFoundError",
     ["PermissionError", "EOFError", "SyntaxError"],
     "FileNotFoundError is a subclass of OSError raised for a missing file."),
    ("When does the else block of a try statement run?", "Only when no exception was raised in try",
     ["Always, even after an exception", "Before the try block", "Only when finally is omitted"],
     "try's else clause is for code that should run only after successful execution."),
    ("What does the raise statement do?", "Raises an exception immediately",
     ["Ignores the next exception", "Closes the current file", "Prints the call stack and continues"],
     "raise stops normal flow and propagates the given exception."),
    ("What does opening a file with mode 'a' do?", "Appends to the end, creating the file if it does not exist",
     ["Overwrites the file from the start", "Opens it read-only", "Deletes the file before writing"],
     "Mode 'a' preserves existing content and writes new data at the end."),
    ("What does file.readlines() return?", "A list of lines from the file",
     ["A single string containing all lines", "The number of lines", "A dictionary of line numbers"],
     "Each line becomes an item in the returned list, usually including newline characters."),
    ("Which exception does 10 / '2' raise?", "TypeError",
     ["ValueError", "ZeroDivisionError", "NameError"],
     "Dividing an integer by a string uses an unsupported operand type, so TypeError is raised."),
    ("What does a bare except: clause catch?", "Every exception, including SystemExit and KeyboardInterrupt",
     ["Only ValueError", "Only exceptions raised inside functions", "No exceptions at all"],
     "A bare except catches BaseException, which can hide serious errors; catch specific exceptions instead."),
])

_python_intermediate += _rows("hard", "Core language", [
    ("What does the walrus operator := do?", "Assigns a value inside a larger expression",
     ["Compares two values for equality", "Deletes a variable after use", "Marks a variable as constant"],
     "The assignment expression lets you bind and test a value in one step."),
    ("What is the purpose of __slots__ in a class?", "Restricting instance attributes and reducing per-object memory",
     ["Making every method static", "Preventing the class from being imported", "Automatically closing files"],
     "Defining __slots__ removes the per-instance __dict__, saving memory when many objects exist."),
    ("Which keyword makes a function produce values lazily as a generator?", "yield",
     ["return", "emit", "await"],
     "A function containing yield returns a generator iterator."),
    ("How does range differ from a list in Python 3?", "range represents a sequence lazily without storing every item",
     ["range can only contain strings", "range stores every item in memory like a list", "range cannot be iterated more than once"],
     "range computes values on demand and uses constant memory for large bounds."),
    ("What does a decorator do?", "Wraps a function or class to modify its behaviour",
     ["Creates a new database table", "Converts a function into a string", "Prevents a function from raising exceptions"],
     "A decorator receives the target and returns a replacement, often adding setup or logging."),
    ("What does the global keyword do inside a function?", "Allows assigning to a module-level variable",
     ["Creates a new local variable", "Imports every module", "Makes a variable read-only"],
     "Without global, assigning to a name inside a function creates a local variable."),
    ("What does the nonlocal keyword let a nested function modify?", "A variable in an enclosing function scope",
     ["A module-level variable", "A built-in constant", "An attribute on every class"],
     "nonlocal binds a name from the nearest enclosing function scope."),
    ("Which two methods must a context manager usually implement?", "__enter__ and __exit__",
     ["__init__ and __del__", "__open__ and __close__", "__start__ and __stop__"],
     "The with statement calls __enter__ on entry and __exit__ on exit."),
    ("What happens when you iterate directly over an open file object?", "It yields one line at a time",
     ["It yields one character at a time", "It loads the whole file into a list of bytes", "It raises an error until read() is called"],
     "File objects are iterators over their lines, which is memory-friendly for large files."),
])

_python_intermediate += _rows("hard", "Functions and classes", [
    ("What does functools.wraps preserve when building decorators?", "The wrapped function's name, docstring and other metadata",
     ["The original function's local variables", "The caller's arguments", "The return value's type"],
     "wraps copies __name__, __doc__ and related attributes onto the wrapper function."),
    ("What does a @property with no setter create?", "A read-only attribute-style property",
     ["A class that cannot be instantiated", "A property that can only be deleted", "A static method"],
     "Assigning to the property raises AttributeError unless a setter is defined."),
    ("What is a metaclass in Python?", "A class whose instances are classes",
     ["A class with no methods", "A function that returns a module", "A built-in dictionary subclass"],
     "Metaclasses control how classes themselves are created and configured, using type or a subclass."),
    ("What does defining __call__ on a class make its instances do?", "Become callable like a function",
     ["Become iterable automatically", "Become hashable only", "Become immutable"],
     "Calling an instance invokes its __call__ method with the supplied arguments."),
    ("How does __repr__ differ from __str__?", "__repr__ aims to be an unambiguous developer representation; __str__ is for readable display",
     ["__repr__ is only for numbers", "__str__ must return a dictionary", "They always return the same text by default"],
     "repr(obj) uses __repr__ for debugging, while str(obj) and print use __str__."),
    ("What does an abstract base class prevent?", "Instantiating the base class until abstract methods are implemented",
     ["Subclassing the class", "Importing the class", "Defining methods on subclasses"],
     "Classes using ABC with @abstractmethod cannot be instantiated directly."),
    ("Which type of inheritance order does Python 3 use for its MRO?", "C3 linearization",
     ["Depth-first left-to-right without rules", "Random order", "Alphabetical order"],
     "The C3 algorithm produces a consistent MRO that preserves local precedence order."),
    ("What happens to a class attribute of mutable type if modified through an instance?", "The shared class attribute itself may be changed",
     ["A new independent copy is made automatically", "Python raises AttributeError", "The class attribute is deleted"],
     "mutating a shared list on the class affects every instance unless each instance has its own copy."),
])

_python_intermediate += _rows("hard", "Errors and files", [
    ("What happens to a finally block if the except block raises a new exception?", "The finally block still runs",
     ["The finally block is skipped", "The new exception is silently ignored", "The program restarts"],
     "finally is designed for cleanup and executes even when an exception propagates."),
    ("What does except ValueError as err bind?", "The raised ValueError instance to the name err",
     ["The error message only as text", "The line number of the error", "A copy of the traceback object"],
     "The as clause stores the exception object so its attributes can be inspected."),
    ("How does read() differ from readline()?", "read() returns the remaining contents as one string; readline() returns one line",
     ["read() reads only one character", "readline() reads the whole file", "They are identical"],
     "read(size) can also limit characters, while readline() stops at the next newline."),
    ("What does encoding='utf-8' specify when opening a text file?", "How bytes are decoded into characters and encoded back",
     ["The file's permission mode", "The maximum file size", "Whether the file is compressed"],
     "UTF-8 is a character encoding; specifying it prevents platform-dependent defaults."),
    ("What type does reading a file opened with 'rb' mode return?", "bytes",
     ["str", "bytearray", "list of ints"],
     "Binary mode performs no text decoding, so reads return bytes objects."),
    ("Which exception is raised when an assert statement fails?", "AssertionError",
     ["ValueError", "LogicError", "TestFailure"],
     "assert raises AssertionError when its condition is false and no custom message/exception is supplied."),
    ("If a try block executes a return statement, what happens to a matching finally block?", "It runs before the function actually returns",
     ["It is skipped completely", "It runs only if return has no value", "It runs after the caller resumes"],
     "Python runs finally during unwinding, including before returning from the function."),
    ("Why is a bare except considered bad practice?", "It also catches SystemExit and KeyboardInterrupt and can hide real bugs",
     ["It is a syntax error in Python 3", "It only catches exceptions in the global scope", "It disables logging"],
     "Catch specific exceptions such as Exception or ValueError so unexpected conditions are not swallowed."),
])

QUESTIONS = {
    "Python Fundamentals": _python_fundamentals,
    "Python Intermediate": _python_intermediate,
}
