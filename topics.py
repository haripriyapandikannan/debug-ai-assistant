LEVELS = ["easy", "medium", "hard"]
LEVEL_LABELS = {"easy": "Easy", "medium": "Medium", "hard": "Hard"}
XP = {"easy": 10, "medium": 20, "hard": 30}

TOPICS = [
    {"id": "variables", "name": "Variables & Data Types", "subtopics": ["Variables", "int, float, str, bool", "Type conversion"]},
    {"id": "io", "name": "Input / Output", "subtopics": ["input()", "print() formatting", "f-strings"]},
    {"id": "operators", "name": "Operators", "subtopics": ["Arithmetic", "Comparison", "Logical", "Assignment"]},
    {"id": "conditions", "name": "Conditional Statements", "subtopics": ["if / elif / else", "Nested conditions", "Ternary"]},
    {"id": "loops", "name": "Loops", "subtopics": ["for", "while", "break / continue", "Nested loops"]},
    {"id": "strings", "name": "Strings", "subtopics": ["Indexing & slicing", "String methods", "Palindromes"]},
    {"id": "lists", "name": "Lists", "subtopics": ["Indexing", "Methods", "Sorting", "Searching"]},
    {"id": "tuples_sets", "name": "Tuples & Sets", "subtopics": ["Tuples", "Sets", "Set operations"]},
    {"id": "dicts", "name": "Dictionaries", "subtopics": ["Keys & values", "Counting", "Iteration"]},
    {"id": "functions", "name": "Functions", "subtopics": ["Parameters", "Return values", "Default args", "Scope"]},
    {"id": "recursion", "name": "Recursion", "subtopics": ["Base case", "Factorial & Fibonacci", "Recursive sums"]},
    {"id": "files", "name": "File Handling", "subtopics": ["Read & write", "File modes", "with statement"]},
    {"id": "exceptions", "name": "Exception Handling", "subtopics": ["try / except", "finally", "raise"]},
    {"id": "oop", "name": "OOP (Classes & Objects)", "subtopics": ["Classes", "__init__", "Methods", "Inheritance"]},
    {"id": "modules", "name": "Modules & Comprehensions", "subtopics": ["import", "math / random", "List comprehensions"]},
]
TOPIC_BY_ID = {t["id"]: t for t in TOPICS}
