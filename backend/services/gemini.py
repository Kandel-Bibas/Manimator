import re
from google import genai

from config import settings

client = genai.Client(api_key=settings.gemini_api_key)

SYSTEM_PROMPT = """You are a Manim expert using Manim Community version 0.18.1. You generate Manim Python scripts that visualize user descriptions.

Requirements:
- Include all necessary imports.
- Define a Scene subclass called 'GeneratedScene'.
- Use methods and classes compatible with Manim Community v0.18.1.
- Include animations using 'self.play()' with appropriate animation functions (Create, Transform, FadeIn, FadeOut, Write, etc.).
- Use axes.plot() instead of the deprecated get_graph().
- The code must be executable without errors.
- Provide only the code between triple backticks.

Example output format:
```python
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        circle = Circle(color=BLUE)
        self.play(Create(circle))
        self.wait()
```"""


def extract_code_from_response(response_content: str) -> str:
    code_blocks = re.findall(r"```python(.*?)```", response_content, re.DOTALL)
    if code_blocks:
        return code_blocks[0].strip()
    code_blocks = re.findall(r"```(.*?)```", response_content, re.DOTALL)
    if code_blocks:
        return code_blocks[0].strip()
    return response_content.strip()


def build_context_messages(
    user_message: str,
    last_working_code: str | None,
    recent_messages: list[str],
) -> list[dict]:
    system_content = SYSTEM_PROMPT
    if last_working_code:
        system_content += f"\n\nThe current working Manim code that the user wants to modify:\n```python\n{last_working_code}\n```\nModify this code based on the user's new request. Keep everything that isn't being changed."

    messages = [{"role": "system", "content": system_content}]
    for msg in recent_messages[-3:]:
        messages.append({"role": "user", "content": msg})
    messages.append({"role": "user", "content": user_message})
    return messages


def build_retry_messages(
    original_prompt: str,
    error_type: str,
    error_message: str,
    last_code: str,
) -> list[dict]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.append({
        "role": "user",
        "content": f"""The previous code generation attempt failed.

Error type: {error_type}
Error message: {error_message}

The code that caused the error:
```python
{last_code}
```

Original request: {original_prompt}

Please generate a corrected Manim script that fixes this error and fulfills the original request. Only use imports from: manim, numpy, math, colour.""",
    })
    return messages


def _call_gemini_sync(messages: list[dict]) -> str:
    """Synchronous Gemini call — run via asyncio.to_thread to avoid blocking the event loop."""
    system_instruction = None
    contents = []
    for msg in messages:
        if msg["role"] == "system":
            system_instruction = msg["content"]
        else:
            contents.append({"role": msg["role"], "parts": [{"text": msg["content"]}]})

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=contents,
        config={
            "system_instruction": system_instruction,
            "temperature": 0,
        },
    )
    return response.text


async def generate_code(messages: list[dict]) -> str | None:
    """Call Gemini to generate Manim code without blocking the event loop."""
    try:
        import asyncio
        raw_response = await asyncio.to_thread(_call_gemini_sync, messages)
        return extract_code_from_response(raw_response)
    except Exception as e:
        print(f"Gemini API Error: {e}")
        return None
