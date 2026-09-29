"""local-step-router: route agent steps between a local LLM and a frontier model.

Companion code for the book 「ローカルLLMに回すのは、1ステップずつ」 (ken imoto, 2026).
"""
from . import gate, judge, router, threshold, typed_return  # noqa: F401

__version__ = "0.1.0"
