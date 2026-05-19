"""
SQLiPecker REPL - Interactive Command Line Interface

This module provides an interactive REPL (Read-Eval-Print Loop) interface
for SQLiPecker, similar to cai, claude-code, and other modern CLI tools.
"""

from repl.core import SQLiPeckerREPL, run_interactive
from repl.commands import register_all_commands
from repl.session import SessionManager

__all__ = [
    'SQLiPeckerREPL',
    'run_interactive', 
    'register_all_commands',
    'SessionManager'
]

__version__ = '1.0.0'
