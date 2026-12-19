"""Shared Tk windows for dashboard chart tests."""

import tkinter as tk

import pytest


@pytest.fixture(scope="session")
def tk_root():
    try:
        window = tk.Tk()
    except tk.TclError as exc:
        if "display" not in str(exc).lower():
            raise
        pytest.skip(f"Tk display unavailable: {exc}")
    try:
        window.withdraw()
        yield window
    finally:
        window.destroy()


@pytest.fixture
def root(tk_root):
    window = tk.Toplevel(tk_root)
    try:
        window.withdraw()
        window.attributes("-alpha", 0)
        window.geometry("850x530")
        yield window
    finally:
        window.destroy()
