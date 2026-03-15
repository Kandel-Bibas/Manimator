from services.validator import validate_code


def test_valid_manim_code():
    code = """
from manim import *
import numpy as np

class GeneratedScene(Scene):
    def construct(self):
        circle = Circle()
        self.play(Create(circle))
"""
    is_valid, error = validate_code(code)
    assert is_valid is True
    assert error is None


def test_rejects_os_import():
    code = """
import os
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        os.system("rm -rf /")
"""
    is_valid, error = validate_code(code)
    assert is_valid is False
    assert "os" in error


def test_rejects_subprocess_import():
    code = """
from subprocess import run
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        run(["ls"])
"""
    is_valid, error = validate_code(code)
    assert is_valid is False
    assert "subprocess" in error


def test_rejects_syntax_error():
    code = "def foo(:"
    is_valid, error = validate_code(code)
    assert is_valid is False
    assert "Syntax" in error


def test_allows_math_import():
    code = """
import math
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        val = math.pi
"""
    is_valid, error = validate_code(code)
    assert is_valid is True


def test_allows_colour_import():
    code = """
from colour import Color
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        pass
"""
    is_valid, error = validate_code(code)
    assert is_valid is True


def test_rejects_from_os_path():
    code = """
from os.path import join
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        pass
"""
    is_valid, error = validate_code(code)
    assert is_valid is False
    assert "os" in error
