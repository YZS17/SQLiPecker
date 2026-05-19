"""
SQLiPecker Session Management - Persistent session handling

This module provides session management capabilities for the REPL,
including saving/loading sessions, configuration persistence, and
test history tracking.
"""

import os
import json
import time
import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict

from rich.console import Console
from rich.table import Table

console = Console()


@dataclass
class TestResult:
    """Represents a single test result."""
    url: str
    timestamp: float
    status: str  # "completed", "failed", "skipped"
    injection_found: bool = False
    injection_type: str = ""
    model_used: str = ""
    tokens_used: int = 0
    runtime: float = 0.0
    error_message: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TestResult':
        return cls(**data)


@dataclass
class ConversationEntry:
    """Represents a single conversation entry."""
    role: str  # "user" or "assistant"
    content: str
    timestamp: float
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ConversationEntry':
        return cls(**data)


class SessionManager:
    """
    Manages session persistence and state.
    
    Features:
    - Save/load sessions to JSON files
    - Track test history
    - Manage conversation context
    - Configuration persistence
    """
    
    def __init__(self, 
                 log_dir: str = "logs",
                 session_id: str = None):
        """
        Initialize the session manager.
        
        Args:
            log_dir: Directory for session files
            session_id: Optional session ID (auto-generated if not provided)
        """
        self.log_dir = Path(log_dir)
        self.sessions_dir = self.log_dir / "sessions"
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate session ID
        self.session_id = session_id or datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Session data
        self.config: Dict[str, Any] = {}
        self.test_history: List[TestResult] = []
        self.conversation: List[ConversationEntry] = []
        self.current_url: Optional[str] = None
        self.model: str = "deepseek-chat"
        
        # State
        self.created_at = time.time()
        self.last_activity = time.time()
        
    def _get_session_file(self, session_id: str = None) -> Path:
        """Get the path to a session file."""
        sid = session_id or self.session_id
        return self.sessions_dir / f"session_{sid}.json"
    
    def update_activity(self):
        """Update last activity timestamp."""
        self.last_activity = time.time()
    
    def set_config(self, key: str, value: Any):
        """Set a configuration value."""
        self.config[key] = value
        self.update_activity()
    
    def get_config(self, key: str, default: Any = None) -> Any:
        """Get a configuration value."""
        return self.config.get(key, default)
    
    def add_test_result(self, result: TestResult):
        """Add a test result to history."""
        self.test_history.append(result)
        self.update_activity()
    
    def add_conversation_entry(self, role: str, content: str):
        """Add a conversation entry."""
        entry = ConversationEntry(
            role=role,
            content=content,
            timestamp=time.time()
        )
        self.conversation.append(entry)
        self.update_activity()
    
    def get_recent_conversation(self, limit: int = 10) -> List[ConversationEntry]:
        """Get recent conversation entries."""
        return self.conversation[-limit:]
    
    def clear_conversation(self):
        """Clear conversation history."""
        self.conversation = []
        self.update_activity()
    
    def save(self, filename: str = None) -> Path:
        """
        Save the current session to a file.
        
        Args:
            filename: Optional filename (auto-generated if not provided)
            
        Returns:
            Path to the saved session file
        """
        self.update_activity()
        
        session_data = {
            "session_id": self.session_id,
            "created_at": self.created_at,
            "last_activity": self.last_activity,
            "config": self.config,
            "current_url": self.current_url,
            "model": self.model,
            "test_history": [r.to_dict() for r in self.test_history],
            "conversation": [e.to_dict() for e in self.conversation[-50:]],  # Keep last 50
        }
        
        filepath = self._get_session_file()
        if filename:
            filepath = self.sessions_dir / filename
            if not filepath.suffix == '.json':
                filepath = filepath.with_suffix('.json')
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(session_data, f, indent=2, ensure_ascii=False)
            console.print(f"[green]Session saved to: {filepath}[/]")
            return filepath
        except Exception as e:
            console.print(f"[red]Failed to save session: {e}[/]")
            raise
    
    def load(self, session_id: str = None, filename: str = None) -> bool:
        """
        Load a session from a file.
        
        Args:
            session_id: Session ID to load
            filename: Direct filename to load
            
        Returns:
            bool: True if loaded successfully
        """
        if filename:
            filepath = self.sessions_dir / filename
        elif session_id:
            filepath = self._get_session_file(session_id)
        else:
            return False
        
        if not filepath.exists():
            console.print(f"[red]Session file not found: {filepath}[/]")
            return False
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                session_data = json.load(f)
            
            self.session_id = session_data.get("session_id", self.session_id)
            self.created_at = session_data.get("created_at", self.created_at)
            self.last_activity = session_data.get("last_activity", time.time())
            self.config = session_data.get("config", {})
            self.current_url = session_data.get("current_url")
            self.model = session_data.get("model", self.model)
            self.test_history = [
                TestResult.from_dict(r) for r in session_data.get("test_history", [])
            ]
            self.conversation = [
                ConversationEntry.from_dict(e) for e in session_data.get("conversation", [])
            ]
            
            console.print(f"[green]Session loaded: {self.session_id}[/]")
            return True
            
        except Exception as e:
            console.print(f"[red]Failed to load session: {e}[/]")
            return False
    
    def list_sessions(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        List available sessions.
        
        Args:
            limit: Maximum number of sessions to return
            
        Returns:
            List of session info dictionaries
        """
        sessions = []
        
        for filepath in sorted(self.sessions_dir.glob("session_*.json"), 
                               key=lambda p: p.stat().st_mtime, 
                               reverse=True)[:limit]:
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                sessions.append({
                    "session_id": data.get("session_id", filepath.stem),
                    "created_at": data.get("created_at", 0),
                    "last_activity": data.get("last_activity", 0),
                    "url": data.get("current_url", ""),
                    "tests": len(data.get("test_history", [])),
                    "file": filepath.name,
                })
            except Exception:
                continue
        
        return sessions
    
    def display_sessions(self, limit: int = 10):
        """Display available sessions in a table."""
        sessions = self.list_sessions(limit)
        
        if not sessions:
            console.print("[yellow]No saved sessions found.[/]")
            return
        
        table = Table(title="Saved Sessions")
        table.add_column("#", style="dim")
        table.add_column("Session ID")
        table.add_column("Last Activity")
        table.add_column("URL", max_width=40)
        table.add_column("Tests")
        
        for i, session in enumerate(sessions, 1):
            last_act = datetime.datetime.fromtimestamp(
                session["last_activity"]
            ).strftime("%Y-%m-%d %H:%M")
            
            url = session["url"][:40] + "..." if len(session["url"]) > 40 else session["url"]
            
            table.add_row(
                str(i),
                session["session_id"],
                last_act,
                url or "-",
                str(session["tests"])
            )
        
        console.print(table)
        console.print("\n[dim]Use /load <session_id> to load a session[/]")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get session statistics."""
        total_tests = len(self.test_history)
        successful_tests = sum(1 for t in self.test_history if t.injection_found)
        
        return {
            "session_id": self.session_id,
            "created_at": datetime.datetime.fromtimestamp(self.created_at).isoformat(),
            "last_activity": datetime.datetime.fromtimestamp(self.last_activity).isoformat(),
            "total_tests": total_tests,
            "successful_injections": successful_tests,
            "success_rate": f"{(successful_tests / total_tests * 100):.1f}%" if total_tests > 0 else "N/A",
            "conversation_entries": len(self.conversation),
            "current_url": self.current_url,
            "model": self.model,
        }
    
    def display_stats(self):
        """Display session statistics."""
        stats = self.get_stats()
        
        table = Table(title="Session Statistics", show_header=False)
        table.add_column("Property", style="cyan")
        table.add_column("Value")
        
        for key, value in stats.items():
            # Format key for display
            display_key = key.replace("_", " ").title()
            table.add_row(display_key, str(value))
        
        console.print(table)


class ConfigManager:
    """
    Manages global and project-level configuration.
    """
    
    DEFAULT_CONFIG = {
        "default_model": "deepseek-chat",
        "use_waf": False,
        "use_vote_agent": True,
        "show_task_tree": True,
        "batch_mode": False,
        "timeout": 30,
        "max_retries": 3,
        "log_level": "INFO",
    }
    
    def __init__(self, config_dir: str = "data"):
        """
        Initialize the config manager.
        
        Args:
            config_dir: Directory for config files
        """
        self.config_dir = Path(config_dir)
        self.config_file = self.config_dir / "settings.json"
        self.config: Dict[str, Any] = {}
        
        self._load()
    
    def _load(self):
        """Load configuration from file."""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self.config = json.load(f)
                # Merge with defaults
                self.config = {**self.DEFAULT_CONFIG, **self.config}
            except Exception:
                self.config = self.DEFAULT_CONFIG.copy()
        else:
            self.config = self.DEFAULT_CONFIG.copy()
    
    def save(self):
        """Save configuration to file."""
        try:
            self.config_dir.mkdir(parents=True, exist_ok=True)
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            console.print(f"[red]Failed to save config: {e}[/]")
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value."""
        return self.config.get(key, default)
    
    def set(self, key: str, value: Any):
        """Set a configuration value."""
        self.config[key] = value
        self.save()
    
    def display(self):
        """Display current configuration."""
        table = Table(title="Current Configuration", show_header=False)
        table.add_column("Setting", style="cyan")
        table.add_column("Value")
        
        for key, value in sorted(self.config.items()):
            table.add_row(key, str(value))
        
        console.print(table)


# Global instances
_session_manager: Optional[SessionManager] = None
_config_manager: Optional[ConfigManager] = None


def get_session_manager(log_dir: str = "logs") -> SessionManager:
    """Get the global session manager instance."""
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager(log_dir)
    return _session_manager


def get_config_manager(config_dir: str = "data") -> ConfigManager:
    """Get the global config manager instance."""
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigManager(config_dir)
    return _config_manager
