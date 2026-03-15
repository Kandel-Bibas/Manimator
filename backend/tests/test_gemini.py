from services.gemini import extract_code_from_response, build_context_messages, build_retry_messages


def test_extract_code_from_python_fences():
    response = """Here's the code:

```python
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        circle = Circle()
        self.play(Create(circle))
```

This will create a circle animation."""
    code = extract_code_from_response(response)
    assert "class GeneratedScene" in code
    assert "Create(circle)" in code


def test_extract_code_from_generic_fences():
    response = """```
from manim import *
class GeneratedScene(Scene):
    def construct(self):
        pass
```"""
    code = extract_code_from_response(response)
    assert "class GeneratedScene" in code


def test_extract_code_no_fences():
    response = """from manim import *
class GeneratedScene(Scene):
    def construct(self):
        pass"""
    code = extract_code_from_response(response)
    assert "class GeneratedScene" in code


def test_build_context_first_message():
    messages = build_context_messages(
        user_message="draw a sine wave",
        last_working_code=None,
        recent_messages=[],
    )
    assert len(messages) >= 2
    assert messages[0]["role"] == "system"
    assert "Manim" in messages[0]["content"]
    assert messages[-1]["role"] == "user"
    assert "sine wave" in messages[-1]["content"]


def test_build_context_with_prior_code():
    prior_code = "from manim import *\nclass GeneratedScene(Scene): ..."
    messages = build_context_messages(
        user_message="make it red",
        last_working_code=prior_code,
        recent_messages=["draw a circle"],
    )
    system_content = messages[0]["content"]
    assert prior_code in system_content or any(
        prior_code in m["content"] for m in messages
    )


def test_build_retry_context():
    messages = build_retry_messages(
        original_prompt="draw a sine wave",
        error_type="render_error",
        error_message="NameError: name 'NumberPlane' is not defined",
        last_code="from manim import *\nclass GeneratedScene...",
    )
    assert any("render_error" in m["content"] for m in messages)
    assert any("NumberPlane" in m["content"] for m in messages)
