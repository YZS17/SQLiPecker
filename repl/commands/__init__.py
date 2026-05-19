"""
SQLiPecker REPL Commands - Command system for the interactive REPL

This module provides a modular command system that allows easy extension
of the REPL with new commands.
"""

from typing import Dict, List, Callable, Optional, Any
from rich.console import Console

console = Console()

# Global command registry
_COMMAND_REGISTRY: Dict[str, Callable] = {}


class Command:
    """
    Base class for REPL commands.
    
    Commands can be created by subclassing this class and implementing
    the handle() method.
    
    Example:
        class TestCommand(Command):
            def __init__(self):
                super().__init__(
                    name="/test",
                    description="Run SQL injection test",
                    aliases=["/t"]
                )
            
            def handle(self, args: Optional[List[str]] = None) -> bool:
                # Command logic here
                return True
    """
    
    def __init__(self, 
                 name: str, 
                 description: str = "",
                 aliases: List[str] = None):
        """
        Initialize a command.
        
        Args:
            name: Command name (e.g., "/help")
            description: Brief description of the command
            aliases: List of alternative names (e.g., ["/h", "/?"])
        """
        self.name = name
        self.description = description
        self.aliases = aliases or []
        self._subcommands: Dict[str, Dict[str, Any]] = {}
        
    def add_subcommand(self, name: str, description: str, handler: Callable):
        """
        Add a subcommand to this command.
        
        Args:
            name: Subcommand name
            description: Subcommand description
            handler: Function to handle the subcommand
        """
        self._subcommands[name] = {
            "description": description,
            "handler": handler
        }
    
    def handle(self, args: Optional[List[str]] = None) -> bool:
        """
        Handle the command.
        
        Args:
            args: Command arguments
            
        Returns:
            bool: True to continue REPL, False to exit
        """
        # If no args and has subcommands, show help
        if not args and self._subcommands:
            return self._show_subcommands_help()
        
        # Check if first arg is a subcommand
        if args and args[0] in self._subcommands:
            handler = self._subcommands[args[0]]["handler"]
            return handler(args[1:] if len(args) > 1 else [])
        
        # Default implementation
        console.print(f"[yellow]Command {self.name} not implemented[/]")
        return True
    
    def _show_subcommands_help(self) -> bool:
        """Show help for subcommands."""
        from rich.table import Table
        
        table = Table(title=f"{self.name} Subcommands")
        table.add_column("Subcommand", style="cyan")
        table.add_column("Description")
        
        for name, info in self._subcommands.items():
            table.add_row(name, info["description"])
        
        console.print(table)
        return True
    
    def register(self, registry: Dict[str, Callable] = None):
        """
        Register this command with the global registry.
        
        Args:
            registry: Optional registry to register with (defaults to global)
        """
        target = registry or _COMMAND_REGISTRY
        target[self.name] = self.handle
        
        # Set description attribute
        setattr(self.handle, 'description', self.description)
        
        for alias in self.aliases:
            target[alias] = self.handle


def register_command(command: Command, registry: Dict[str, Callable] = None):
    """
    Register a command with the registry.
    
    Args:
        command: Command instance to register
        registry: Optional registry (defaults to global)
    """
    command.register(registry)


def get_command_registry() -> Dict[str, Callable]:
    """Get the global command registry."""
    return _COMMAND_REGISTRY.copy()


def clear_registry():
    """Clear the global command registry."""
    _COMMAND_REGISTRY.clear()


# ==================== Standard Commands ====================

class HelpCommand(Command):
    """Show help information."""
    
    def __init__(self, repl):
        super().__init__(
            name="/help",
            description="Show help information",
            aliases=["/h", "/?"]
        )
        self.repl = repl
    
    def handle(self, args: Optional[List[str]] = None) -> bool:
        return self.repl._cmd_help(args or [])


class UrlCommand(Command):
    """Set or show target URL."""
    
    def __init__(self, repl):
        super().__init__(
            name="/url",
            description="Set or show target URL",
            aliases=["/u"]
        )
        self.repl = repl
    
    def handle(self, args: Optional[List[str]] = None) -> bool:
        return self.repl._cmd_url(args or [])


class TestCommand(Command):
    """Run SQL injection test."""
    
    def __init__(self, repl):
        super().__init__(
            name="/test",
            description="Run SQL injection test",
            aliases=["/t"]
        )
        self.repl = repl
    
    def handle(self, args: Optional[List[str]] = None) -> bool:
        return self.repl._cmd_test(args or [])


class ModelCommand(Command):
    """Show or change AI model."""
    
    def __init__(self, repl):
        super().__init__(
            name="/model",
            description="Show or change AI model",
            aliases=["/m"]
        )
        self.repl = repl
        
        # Add subcommands
        self.add_subcommand("list", "List available models", self._list_models)
    
    def _list_models(self, args: List[str] = None) -> bool:
        return self.repl._cmd_models(args or [])
    
    def handle(self, args: Optional[List[str]] = None) -> bool:
        if args and args[0] == "list":
            return self._list_models(args[1:] if len(args) > 1 else [])
        return self.repl._cmd_model(args or [])


class ConfigCommand(Command):
    """View or edit configuration."""
    
    def __init__(self, repl):
        super().__init__(
            name="/config",
            description="View or edit configuration",
            aliases=["/cfg"]
        )
        self.repl = repl
        
        # Add subcommands
        self.add_subcommand("set", "Set a configuration value", self._set_config)
        self.add_subcommand("get", "Get a configuration value", self._get_config)
    
    def _set_config(self, args: List[str] = None) -> bool:
        if not args or len(args) < 2:
            console.print("[red]Usage: /config set <key> <value>[/]")
            return True
        return self.repl._cmd_config(["set"] + args)
    
    def _get_config(self, args: List[str] = None) -> bool:
        return self.repl._cmd_config(args or [])
    
    def handle(self, args: Optional[List[str]] = None) -> bool:
        if args and args[0] == "set":
            return self._set_config(args[1:] if len(args) > 1 else [])
        return self.repl._cmd_config(args or [])


class QuitCommand(Command):
    """Exit the REPL."""
    
    def __init__(self, repl):
        super().__init__(
            name="/quit",
            description="Exit the REPL",
            aliases=["/q", "/exit"]
        )
        self.repl = repl
    
    def handle(self, args: Optional[List[str]] = None) -> bool:
        return self.repl._cmd_quit(args or [])


# ==================== Command Registration ====================

def register_all_commands(repl) -> Dict[str, Callable]:
    """
    Register all standard commands with the REPL.
    
    Args:
        repl: SQLiPeckerREPL instance
        
    Returns:
        Dict of registered commands
    """
    commands = [
        HelpCommand(repl),
        UrlCommand(repl),
        TestCommand(repl),
        ModelCommand(repl),
        ConfigCommand(repl),
        QuitCommand(repl),
    ]
    
    for cmd in commands:
        cmd.register()
    
    return get_command_registry()
