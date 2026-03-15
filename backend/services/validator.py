import ast

ALLOWED_MODULES = {"manim", "numpy", "math", "colour", "random", "itertools", "functools"}


def validate_code(code: str) -> tuple[bool, str | None]:
    """Validate generated Manim code for syntax and import safety.

    Returns (is_valid, error_message). error_message is None if valid.
    """
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return False, f"Syntax error: {e.msg} (line {e.lineno})"

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_module = alias.name.split(".")[0]
                if root_module not in ALLOWED_MODULES:
                    return False, f"Disallowed import: '{alias.name}'. Only {ALLOWED_MODULES} are allowed."
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root_module = node.module.split(".")[0]
                if root_module not in ALLOWED_MODULES:
                    return False, f"Disallowed import: 'from {node.module}'. Only {ALLOWED_MODULES} are allowed."

    return True, None
