"""
SQLiPecker REPL Core - Interactive CLI with LLM-powered conversation

Features:
- Natural language conversation with multi-language support
- Slash command system with auto-completion
- Graceful interruption handling (Ctrl+C, Ctrl+D)
- Session management and history
- Precise token usage tracking with official API pricing
- Mid-test intervention capability
"""

import os
import sys
import time
import shlex
import signal
import atexit
import datetime
import re
import json
import threading
from typing import Optional, Dict, Any, List, Callable
from pathlib import Path
from dataclasses import dataclass, field

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.markdown import Markdown
from rich.live import Live
from rich.spinner import Spinner
from rich.columns import Columns
from rich.console import Group
from prompt_toolkit import prompt as pt_prompt
from prompt_toolkit.history import FileHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.styles import Style
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.completion import WordCompleter, Completer, Completion
from prompt_toolkit.formatted_text import HTML

# Import precise token tracker
from repl.cost_tracker import (
    PreciseTokenTracker, 
    GLOBAL_TRACKER,
    record_usage,
    get_model_pricing,
    calculate_cost,
    start_active_timer,
    stop_active_timer,
    start_idle_timer,
    get_active_time,
    get_idle_time,
    get_active_time_seconds,
    get_idle_time_seconds
)

console = Console()

# System prompt for the conversation agent
SYSTEM_PROMPT = """You are SQLiPecker, a professional SQL injection detection assistant.

Your role is to help users test for SQL injection vulnerabilities. You can:

1. **Understand user intent**: Users may describe their testing needs in various ways
2. **Extract key information**: Target URL, testing requirements, special options
3. **Provide helpful responses**: Confirm understanding, explain next steps, offer advice
4. **Be concise**: Keep responses brief and actionable

Current configuration:
- Model: {model}
- WAF Bypass: {waf_status}
- Vote Agent: {vote_status}
- Current Target: {current_url}

If the user provides a URL, confirm it and let them know they can type /test to start testing.
Respond in the same language the user uses (Chinese, English, Japanese, etc.).
Keep responses under 100 words unless explaining complex concepts.
"""

# Try to import existing components
try:
    from env_agent import ENVAgent
    from vote_agent import VoteAgent
    from waf_agent import WAFAgent
    from core_functions import SQLiFunctions
    from utils.APIs.model_manager import get_model
    HAS_AGENTS = True
except ImportError:
    HAS_AGENTS = False


# ==================== Global State ====================

_interrupt_count = 0
_last_interrupt_time = 0
_testing_in_progress = False
_pause_requested = False
_intervention_queue = []


# ==================== Confirmation Manager ====================

class ConfirmationManager:
    """
    Manages confirmation requests between test thread and REPL main thread.
    Enables conversational confirmation instead of prompt_select.
    """
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._reset()
        return cls._instance
    
    def _reset(self):
        """Reset all state."""
        self._pending_confirmation = None
        self._confirmation_result = None
        self._confirmation_event = threading.Event()
        self._lock = threading.Lock()
    
    def request_confirmation(self, confirmation_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Request confirmation from user (called by test thread).
        Blocks until the main thread provides a result.
        
        Args:
            confirmation_type: "param_test" or "sqlmap_execute"
            data: Information about what needs confirmation
        
        Returns:
            Dict with "action" (execute/skip/modify) and optional "modified_data"
        """
        with self._lock:
            self._pending_confirmation = {
                "type": confirmation_type,
                "data": data
            }
            self._confirmation_result = None
            self._confirmation_event.clear()
        
        # Wait for result from main thread
        self._confirmation_event.wait()
        
        with self._lock:
            result = self._confirmation_result or {"action": "skip"}
            self._pending_confirmation = None
            return result
    
    def has_pending_confirmation(self) -> bool:
        """Check if there's a pending confirmation request."""
        with self._lock:
            return self._pending_confirmation is not None
    
    def get_pending_confirmation(self) -> Optional[Dict[str, Any]]:
        """Get the pending confirmation request."""
        with self._lock:
            return self._pending_confirmation
    
    def provide_result(self, result: Dict[str, Any]):
        """Provide confirmation result (called by main thread)."""
        with self._lock:
            self._confirmation_result = result
            self._confirmation_event.set()


# Global confirmation manager instance
CONFIRMATION_MANAGER = ConfirmationManager()


# ==================== Task Memory ====================

@dataclass
class TaskMemory:
    """
    Memory for tracking test tasks and allowing intervention.
    """
    current_phase: str = "idle"
    current_param: str = None
    tested_params: List[str] = field(default_factory=list)
    pending_params: List[str] = field(default_factory=list)
    test_results: Dict[str, Dict] = field(default_factory=dict)
    intervention_requested: bool = False
    intervention_type: str = None
    intervention_data: Dict = field(default_factory=dict)
    
    def set_phase(self, phase: str):
        """Set current test phase."""
        self.current_phase = phase
    
    def set_params(self, params: List[str]):
        """Set parameters to test."""
        self.pending_params = list(params)
        self.tested_params = []
    
    def get_next_param(self) -> Optional[str]:
        """Get next parameter to test."""
        if self.pending_params:
            return self.pending_params.pop(0)
        return None
    
    def mark_tested(self, param: str, result: Dict):
        """Mark a parameter as tested."""
        self.tested_params.append(param)
        self.test_results[param] = result
        self.current_param = None
    
    def request_intervention(self, intervention_type: str, data: Dict = None):
        """Request an intervention."""
        self.intervention_requested = True
        self.intervention_type = intervention_type
        self.intervention_data = data or {}
    
    def clear_intervention(self):
        """Clear intervention flag."""
        self.intervention_requested = False
        self.intervention_type = None
        self.intervention_data = {}
    
    def skip_param(self, param: str):
        """Skip a specific parameter."""
        if param in self.pending_params:
            self.pending_params.remove(param)
    
    def prioritize_param(self, param: str):
        """Move a parameter to the front of the queue."""
        if param in self.pending_params:
            self.pending_params.remove(param)
            self.pending_params.insert(0, param)
    
    def add_param(self, param: str):
        """Add a new parameter to test."""
        if param not in self.pending_params and param not in self.tested_params:
            self.pending_params.append(param)


# ==================== Signal Handling ====================

def _setup_signal_handlers():
    """Set up signal handlers for graceful interruption."""
    def handler(signum, frame):
        global _interrupt_count, _last_interrupt_time, _testing_in_progress, _pause_requested
        
        current_time = time.time()
        
        if _testing_in_progress:
            # Request pause during testing
            _pause_requested = True
            console.print("\n[yellow]⏸ Pause requested... Press Ctrl+C again to force stop[/]")
            return
        
        # Check if this is a double Ctrl+C (within 1 second)
        if current_time - _last_interrupt_time < 1.0:
            console.print("\n[green]Goodbye! 👋[/]")
            sys.exit(0)
        
        _interrupt_count += 1
        _last_interrupt_time = current_time
        
        if _interrupt_count >= 2:
            console.print("\n[green]Goodbye! 👋[/]")
            sys.exit(0)
        else:
            console.print("\n[yellow]Press Ctrl+C again to exit, or type /quit[/]")
    
    signal.signal(signal.SIGINT, handler)


# ==================== Command Completer ====================

class CommandCompleter(Completer):
    """Fuzzy command completer with descriptions."""
    
    def __init__(self, commands: Dict[str, Any]):
        self.commands = commands
        self.command_names = list(commands.keys())
        
    def get_completions(self, document, complete_event):
        text = document.text_before_cursor.lstrip()
        
        if not text.startswith('/'):
            return
            
        parts = text.split()
        if len(parts) == 0:
            return
            
        partial_cmd = parts[0].lower()
        
        for cmd_name in self.command_names:
            if cmd_name.startswith(partial_cmd):
                display_text = cmd_name[len(partial_cmd):]
                cmd_info = self.commands[cmd_name]
                
                if isinstance(cmd_info, dict):
                    description = cmd_info.get('description', '')[:50]
                else:
                    description = ''
                
                yield Completion(
                    display_text,
                    start_position=0,
                    display=f"{cmd_name}",
                    display_meta=description
                )


# ==================== Main REPL Class ====================

class SQLiPeckerREPL:
    """
    Interactive REPL for SQLiPecker with LLM-powered conversation.
    """
    
    def __init__(self, 
                 log_dir: str = "logs",
                 model: str = "deepseek-chat",
                 reasoning_model: str = None,
                 general_model: str = None,
                 batch: bool = False,
                 use_waf: bool = False,
                 use_vote_agent: bool = True,
                 show_task_tree: bool = True,
                 auto_mode: bool = True):
        """Initialize the REPL session.
        
        Args:
            auto_mode: If True, automatically execute tests without confirmation.
                      If False, prompt user to confirm each parameter test and SQLMap command.
        """
        self.console = Console()
        self.log_dir = log_dir
        self.model = model
        self.reasoning_model = reasoning_model or model
        self.general_model = general_model or model
        self.batch = batch
        self.use_waf = use_waf
        self.use_vote_agent = use_vote_agent
        self.show_task_tree = show_task_tree
        self.auto_mode = auto_mode  # Auto mode flag
        
        # Session state
        self.session_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.current_url = None
        self.config = self._load_config()
        
        # Command registry
        self.commands: Dict[str, Callable] = {}
        
        # History
        self.history_dir = Path(log_dir) / "history"
        self.history_dir.mkdir(parents=True, exist_ok=True)
        self.history_file = self.history_dir / "repl_history.txt"
        
        # LLM for conversation
        self._llm = None
        self._conversation_history = []
        
        # Running state
        self.running = True
        self._is_testing = False
        
        # Task memory for intervention
        self.task_memory = TaskMemory()
        
        # Test history for display (stored in task_memory)
        self.test_history: List[Dict] = []
        
        # Setup signal handlers
        _setup_signal_handlers()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file."""
        config_file = Path("data/settings.json")
        if config_file.exists():
            try:
                import json
                with open(config_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "default_model": self.model,
            "use_waf": self.use_waf,
            "use_vote_agent": self.use_vote_agent,
            "show_task_tree": self.show_task_tree,
            "timeout": 30,
        }
    
    def _init_llm(self):
        """Initialize the LLM for conversation."""
        if self._llm is None and HAS_AGENTS:
            try:
                self._llm = get_model(self.model, self.log_dir)
            except Exception as e:
                self.console.print(f"[yellow]Warning: Could not initialize LLM: {e}[/]")
        return self._llm
    
    def _get_system_prompt(self) -> str:
        """Get system prompt with current context."""
        return SYSTEM_PROMPT.format(
            model=self.model,
            waf_status="Enabled" if self.use_waf else "Disabled",
            vote_status="Enabled" if self.use_vote_agent else "Disabled",
            current_url=self.current_url or "Not set"
        )
    
    def _chat_with_llm(self, user_input: str) -> str:
        """Send message to LLM and get response with precise token tracking."""
        llm = self._init_llm()
        if not llm:
            return "Sorry, LLM module is not available. Please check model configuration."
        
        try:
            # Start active timer for LLM call
            start_active_timer()
            start_time = time.time()
            system_prompt = self._get_system_prompt()
            recent_history = self._conversation_history[-10:]
            
            full_prompt = f"{system_prompt}\n\n"
            
            if recent_history:
                full_prompt += "=== Conversation History ===\n"
                for msg in recent_history:
                    role = "User" if msg["role"] == "user" else "Assistant"
                    full_prompt += f"{role}: {msg['content']}\n"
                full_prompt += "=== Current Message ===\n"
            
            full_prompt += f"User: {user_input}\n\nAssistant:"
            
            result = llm.send_new_message(full_prompt)
            
            if isinstance(result, tuple):
                response = result[0]
                # result[1] is conversation_id (string), not usage dict
                # usage is stored in llm.last_usage
            else:
                response = result
            
            # Get generation time
            generation_time = time.time() - start_time
            
            # Stop active timer and start idle timer
            stop_active_timer()
            
            # Extract REAL token usage from API response
            # send_new_message returns (response, conversation_id), usage is in llm.last_usage
            input_tokens = 0
            output_tokens = 0
            
            if hasattr(llm, 'last_usage') and llm.last_usage:
                # Get from ChatGPTAPI.last_usage
                input_tokens = llm.last_usage.get("prompt_tokens", 0)
                output_tokens = llm.last_usage.get("completion_tokens", 0)
            
            # If still no real tokens, estimate (but mark as estimated)
            if input_tokens == 0:
                input_tokens = len(full_prompt.split()) * 2  # rough estimate
            if output_tokens == 0:
                output_tokens = len(response.split()) * 2  # rough estimate
            
            # Record usage with precise cost calculation
            record_usage(
                agent="ConversationAgent",
                model=self.model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cache_hit=False,
                generation_time=generation_time
            )
            
            self._conversation_history.append({"role": "user", "content": user_input})
            self._conversation_history.append({"role": "assistant", "content": response})
            
            return response
            
        except Exception as e:
            stop_active_timer()
            return f"Error processing request: {str(e)}"
    
    def _extract_url(self, text: str) -> Optional[str]:
        """Extract clean URL from text."""
        url_pattern = r'https?://[^\s\u4e00-\u9fff<>"{}|\\^`\[\]]+'
        urls = re.findall(url_pattern, text)
        
        if urls:
            url = urls[0]
            url = url.rstrip('.,;:!?)]\'\"')
            return url
        return None
    
    def _detect_intent(self, text: str) -> Dict[str, Any]:
        """Detect user intent from input."""
        text_lower = text.lower()
        
        return {
            "type": "chat",
            "url": self._extract_url(text),
            "has_test_intent": any(kw in text_lower for kw in 
                ["test", "检测", "测试", "scan", "check", "inject", "注入", "漏洞", "vulnerability", "sqli"]),
            "has_config_intent": any(kw in text_lower for kw in 
                ["config", "配置", "setting", "设置", "model", "模型"]),
            "has_help_intent": any(kw in text_lower for kw in 
                ["help", "帮助", "怎么用", "如何", "usage", "命令", "command"]),
            "has_exit_intent": any(kw in text_lower for kw in 
                ["exit", "quit", "退出", "再见", "bye"]),
            "has_pause_intent": any(kw in text_lower for kw in 
                ["pause", "暂停", "stop", "停止", "wait", "等等", "hold"]),
            "has_skip_intent": any(kw in text_lower for kw in 
                ["skip", "跳过", "ignore", "忽略", "next", "下一个"]),
            "has_cost_intent": any(kw in text_lower for kw in 
                ["cost", "费用", "usage", "统计", "token", "price", "花费"]),
        }
    
    def _display_usage_summary(self, show_agents: bool = False):
        """Display usage summary after each interaction.
        
        Active time is calculated from agent runtimes (ENVAgent + VoteAgent + WAFAgent),
        which includes:
        - LLM response generation time
        - SQLMap execution time
        - Other tool execution time
        """
        summary = GLOBAL_TRACKER.get_summary()
        duration = summary["duration_seconds"]
        
        # Calculate active time from agent runtimes if available
        active_seconds = 0
        if hasattr(self, '_last_test_sqli') and self._last_test_sqli:
            sqli = self._last_test_sqli
            # Get agent runtimes from sqli instance
            env_runtime = getattr(sqli, 'env_runtime', 0)
            vote_runtime = getattr(sqli, 'vote_runtime', 0)
            waf_runtime = getattr(sqli, 'waf_runtime', 0)
            active_seconds = env_runtime + vote_runtime + waf_runtime
            
            # If not available, try from agents directly
            if active_seconds == 0:
                env_agent = getattr(sqli, 'env', None)
                vote_agent = getattr(sqli, 'vote', None)
                if env_agent and hasattr(env_agent, 'get_runtime'):
                    active_seconds += env_agent.get_runtime() or 0
                if vote_agent and hasattr(vote_agent, 'get_runtime'):
                    active_seconds += vote_agent.get_runtime() or 0
        
        # Fallback to timer-based active time
        if active_seconds == 0:
            active_seconds = summary.get("active_time_seconds", 0)
        
        # Format duration
        if duration < 60:
            duration_str = f"{duration:.2f}s"
        elif duration < 3600:
            mins = int(duration // 60)
            secs = duration % 60
            duration_str = f"{mins}m {secs:.2f}s"
        else:
            hours = int(duration // 3600)
            mins = int((duration % 3600) // 60)
            duration_str = f"{hours}h {mins}m"
        
        # Format active time (LLM + tool execution time)
        if active_seconds < 60:
            active_str = f"{active_seconds:.2f}s"
        elif active_seconds < 3600:
            mins = int(active_seconds // 60)
            secs = active_seconds % 60
            active_str = f"{mins}m {secs:.2f}s"
        else:
            hours = int(active_seconds // 3600)
            mins = int((active_seconds % 3600) // 60)
            active_str = f"{hours}h {mins}m"
        
        # Format tokens
        total_tokens = summary["total"]["total_tokens"]
        if total_tokens >= 1_000_000:
            tokens_str = f"{total_tokens/1_000_000:.2f}M"
        elif total_tokens >= 1000:
            tokens_str = f"{total_tokens/1000:.1f}k"
        else:
            tokens_str = str(total_tokens)
        
        # Display inline summary with active time (includes LLM + tools)
        self.console.print(
            f"[dim]⏱ {duration_str} (active: {active_str}) | "
            f"📊 {tokens_str} tokens ({summary['total']['input_tokens']:,} in / {summary['total']['output_tokens']:,} out) | "
            f"💰 {GLOBAL_TRACKER.format_cost(summary['total']['cost_usd'])} | "
            f"🔄 {summary['total']['api_calls']} calls[/]"
        )
    
    # ==================== Display Methods ====================
    
    def display_banner(self):
        """Display welcome banner with command reference panel."""
        # ASCII art banner
        ascii_art = """
   _____  ____    __    _   _____           _             
  / ___/ / __ \\/ /   |_| |  __ \\  ___  __| | _____ _ __ 
  \\___ \\ | |  | |/ /_   _  | |__) / _ \\/ __| |/ / _ \\ '__|
  ____) || |__| / /| | | | |  ___/  __/ (__|   <  __/ |   
 /_____/ \\___\_\\_/ |_| |_| |_|   \\___|\\___|_|\\_\\___|_|   
        """
        self.console.print(f"[bold magenta]{ascii_art}[/]")
        self.console.print("              [cyan]SQL Injection Testing Platform - Interactive CLI[/]")
        self.console.print(f"              [dim]Version: 1.0.0 | Session: {self.session_id}[/]\n")
        
        # Create the main panel with command reference
        self._display_quick_guide_panel()
    
    def _display_quick_guide_panel(self):
        """Display the quick guide panel with commands and workflows."""
        # Left column: Command Reference
        left_content = Text()
        left_content.append("SQLiPecker Command Reference\n", style="bold cyan")
        left_content.append("━" * 42 + "\n", style="dim")
        left_content.append("\n")
        
        # Target Configuration section
        left_content.append("TARGET CONFIGURATION\n", style="bold yellow")
        left_content.append("  /url <target> ", style="cyan")
        left_content.append("- Set target URL\n", style="white")
        left_content.append("  /test", style="cyan")
        left_content.append(" - Run SQL injection test\n", style="white")
        left_content.append("  /status", style="cyan")
        left_content.append(" - Show session status\n\n", style="white")
        
        # AI Model Settings section
        left_content.append("AI MODEL SETTINGS\n", style="bold yellow")
        left_content.append("  /model [name]", style="cyan")
        left_content.append(" - View/change AI model\n", style="white")
        left_content.append("  /models", style="cyan")
        left_content.append(" - List available models\n", style="white")
        left_content.append("  /config", style="cyan")
        left_content.append(" - View configuration\n\n", style="white")
        
        # Features section
        left_content.append("FEATURES\n", style="bold yellow")
        left_content.append("  /waf [on|off]", style="cyan")
        left_content.append(" - Toggle WAF bypass\n", style="white")
        left_content.append("  /vote [on|off]", style="cyan")
        left_content.append(" - Toggle vote agent\n", style="white")
        left_content.append("  /auto [on|off]", style="cyan")
        left_content.append(" - Toggle auto mode\n\n", style="white")
        
        # Other section
        left_content.append("OTHER\n", style="bold yellow")
        left_content.append("  /help", style="cyan")
        left_content.append(" - Show detailed help\n", style="white")
        left_content.append("  /clear", style="cyan")
        left_content.append(" - Clear screen\n", style="white")
        left_content.append("  /quit", style="cyan")
        left_content.append(" - Exit REPL\n", style="white")
        left_content.append("━" * 42, style="dim")
        
        # Right column: Quick Start Workflows
        right_content = Text()
        right_content.append("Quick Start Workflows\n", style="bold green")
        right_content.append("━" * 42 + "\n", style="dim")
        right_content.append("\n")
        
        # Single Target Test
        right_content.append("🎯 Single Target Test\n", style="bold cyan")
        right_content.append("  1. Set target: ", style="white")
        right_content.append("/url http://target.com/page?id=1\n", style="yellow")
        right_content.append("  2. Run test: ", style="white")
        right_content.append("/test\n\n", style="yellow")
        
        # WAF Bypass Mode
        right_content.append("🛡️ WAF Bypass Mode\n", style="bold cyan")
        right_content.append("  1. Enable WAF bypass: ", style="white")
        right_content.append("/waf on\n", style="yellow")
        right_content.append("  2. Run test with bypass: ", style="white")
        right_content.append("/test\n\n", style="yellow")
        
        # Natural Language
        right_content.append("🤖 Natural Language\n", style="bold cyan")
        right_content.append("  • Test http://example.com for SQLi\n", style="dim")
        right_content.append("  • Check this URL for injection: ...\n", style="dim")
        right_content.append("  • 帮我测试这个网站有没有注入漏洞\n\n", style="dim")
        
        # Current Settings
        right_content.append("Current Settings:\n", style="bold cyan")
        right_content.append(f"  Model = ", style="white")
        right_content.append(f"{self.model}\n", style="green")
        right_content.append(f"  WAF Bypass = ", style="white")
        right_content.append(f"{'Enabled' if self.use_waf else 'Disabled'}\n", style="green")
        right_content.append(f"  Vote Agent = ", style="white")
        right_content.append(f"{'Enabled' if self.use_vote_agent else 'Disabled'}\n", style="green")
        right_content.append(f"  Auto Mode = ", style="white")
        right_content.append(f"{'Enabled' if self.auto_mode else 'Disabled'}\n", style="green")
        right_content.append("━" * 42, style="dim")
        
        # Tips section at the bottom
        tips_content = Text()
        tips_content.append("💡 Tips:\n", style="bold yellow")
        tips_content.append("  • Press Ctrl+C twice to exit\n", style="white")
        tips_content.append("  • Press Tab for command completion\n", style="white")
        tips_content.append("  • Use $ prefix for shell commands\n", style="white")
        tips_content.append("  • Type a URL directly to auto-start testing", style="white")
        
        # Create the panel with two columns
        panel = Panel(
            Group(
                Columns([left_content, right_content], padding=(0, 4)),
                Text(""),
                tips_content
            ),
            title="🚀 SQLiPecker Interactive Mode - Type /help for more options",
            border_style="cyan",
            padding=(1, 2)
        )
        
        self.console.print(panel)
        self.console.print()  # Add blank line after panel
    
    # ==================== Command Handlers ====================
    
    def _cmd_help(self, args: List[str]) -> bool:
        """Show help information."""
        table = Table(title="Available Commands", show_header=True, border_style="cyan")
        table.add_column("Command", style="cyan", no_wrap=True)
        table.add_column("Description")
        table.add_column("Example", style="dim")
        
        for cmd, desc, example in [
            ("/help, /h", "Show help message", "/help"),
            ("/url <target>", "Set target URL", "/url http://example.com"),
            ("/test [params...]", "Run test on specified params or all", "/test id cookie"),
            ("/auto [on|off]", "Toggle auto mode (manual confirmation)", "/auto off"),
            ("/pause", "Pause current test", "/pause"),
            ("/resume", "Resume paused test", "/resume"),
            ("/skip <param>", "Skip specific parameter", "/skip user-agent"),
            ("/model [name]", "View/change AI model", "/model gpt-4"),
            ("/models", "List available models", "/models"),
            ("/config", "View configuration", "/config"),
            ("/waf [on|off]", "Toggle WAF bypass", "/waf on"),
            ("/cost", "Show usage statistics", "/cost"),
            ("/history", "Show test history", "/history"),
            ("/status", "Show session status", "/status"),
            ("/clear", "Clear screen", "/clear"),
            ("/quit", "Exit REPL", "/quit"),
        ]:
            table.add_row(cmd, desc, example)
        
        self.console.print(table)
        self.console.print("\n[dim]💡 Auto mode: tests run automatically | Manual mode: confirm each step")
        self.console.print("[dim]💡 Ctrl+C twice to exit | Tab for auto-complete | $ for shell[/]")
        return True
    
    def _cmd_url(self, args: List[str]) -> bool:
        """Set or show target URL."""
        if not args:
            if self.current_url:
                self.console.print(f"[cyan]Current target:[/] {self.current_url}")
            else:
                self.console.print("[yellow]No target URL set.[/]")
            return True
        
        url = args[0]
        if not url.startswith('http'):
            url = 'http://' + url
        
        self.current_url = url
        self.console.print(f"[green]✓ Target set:[/] {self.current_url}")
        return True
    
    def _cmd_test(self, args: List[str]) -> bool:
        """Run SQL injection test with optional parameter selection."""
        global _testing_in_progress, _pause_requested
        
        # Handle specific parameters
        specific_params = None
        if args:
            specific_params = [a for a in args if not a.startswith('http')]
            if args[0].startswith('http'):
                self.current_url = self._extract_url(args[0]) or args[0]
        
        if not self.current_url:
            self.console.print("[red]No target URL set. Use /url <target> first.[/]")
            return True
        
        self.console.print(f"\n[bold cyan]🚀 Starting SQL injection test...[/]")
        self.console.print(f"[dim]Target: {self.current_url}[/]")
        self.console.print(f"[dim]Model: {self.model}[/]")
        self.console.print(f"[dim]WAF Bypass: {'Enabled' if self.use_waf else 'Disabled'}[/]")
        self.console.print(f"[dim]Auto mode: {'Enabled' if self.auto_mode else 'Disabled (manual confirmation)'}[/]")
        if specific_params:
            self.console.print(f"[dim]Specific params: {', '.join(specific_params)}[/]")
        self.console.print("[dim]Press Ctrl+C to pause/intervene[/]\n")
        
        self._is_testing = True
        _testing_in_progress = True
        _pause_requested = False
        test_start_time = time.time()
        self._last_test_sqli = None  # Store sqli instance for runtime extraction
        
        try:
            if HAS_AGENTS:
                from sqli_main import SQLi
                
                # In non-auto mode, batch=False to allow user interaction
                sqli = SQLi(
                    url=self.current_url,
                    log_dir=self.log_dir,
                    model=self.model,
                    reasoning_model=self.reasoning_model,
                    general_model=self.general_model,
                    batch=self.auto_mode,  # batch=True for auto mode, False for manual mode
                    use_waf=self.use_waf,
                    use_vote_agent=self.use_vote_agent,
                    show_task_tree=self.show_task_tree,
                    repl_mode=True  # Enable REPL mode for simplified output
                )
                
                # Store sqli instance for later runtime extraction
                self._last_test_sqli = sqli
                
                # Run test with interruption support
                result = self._run_test_with_interruption_support(sqli)
                
                # Handle result
                if isinstance(result, tuple) and len(result) == 2:
                    success, log_path = result
                    status = "success" if success else "no_vuln"
                elif result == "paused":
                    status = "paused"
                else:
                    status = "completed" if result else "failed"
                
                # Track usage
                test_duration = time.time() - test_start_time
                self.test_history.append({
                    "url": self.current_url,
                    "status": status,
                    "duration": test_duration,
                    "timestamp": time.time()
                })
                
                # Display result
                if status == "paused":
                    pass  # Already handled by intervention menu
                elif status == "success":
                    self.console.print("\n[bold green]✅ Test completed - SQL injection vulnerability detected![/]")
                    self._display_usage_summary()
                elif status == "no_vuln":
                    self.console.print("\n[bold green]✅ Test completed - No SQL injection detected[/]")
                    self._display_usage_summary()
                else:
                    self.console.print("\n[bold green]✅ Test completed[/]")
                    self._display_usage_summary()
            else:
                self.console.print("[red]Agent modules not available.[/]")
                stop_active_timer()
                
        except KeyboardInterrupt:
            stop_active_timer()
            # Store pause state and show intervention menu
            self.task_memory.request_intervention("pause", {"time": time.time()})
            self._show_intervention_menu()
            
        except Exception as e:
            stop_active_timer()
            self.console.print(f"[red]Test failed: {e}[/]")
            import traceback
            traceback.print_exc()
        finally:
            self._is_testing = False
            _testing_in_progress = False
            start_idle_timer()
        
        return True
    
    def _run_test_with_interruption_support(self, sqli):
        """Run test with Ctrl+C interruption and confirmation support."""
        global _pause_requested
        
        try:
            # Run the test in a separate thread so we can handle confirmations
            import threading
            result = [None]
            exception = [None]
            
            def run_test():
                try:
                    result[0] = sqli.start_testing()
                except Exception as e:
                    exception[0] = e
            
            test_thread = threading.Thread(target=run_test, daemon=True)
            test_thread.start()
            
            # Wait for test to complete, checking for pause and confirmations
            while test_thread.is_alive():
                test_thread.join(timeout=0.1)
                
                # Check for pause request
                if _pause_requested:
                    self.console.print("\n[yellow]⏸ Test paused by user[/]")
                    return "paused"
                
                # Check for pending confirmation request
                if CONFIRMATION_MANAGER.has_pending_confirmation():
                    self._handle_confirmation_request()
            
            if exception[0]:
                raise exception[0]
            
            return result[0]
            
        except KeyboardInterrupt:
            return "paused"
    
    def _handle_confirmation_request(self):
        """Handle a pending confirmation request from the test thread."""
        confirmation = CONFIRMATION_MANAGER.get_pending_confirmation()
        if not confirmation:
            return
        
        confirmation_type = confirmation.get("type")
        data = confirmation.get("data", {})
        
        if confirmation_type == "param_list":
            self._handle_param_list_confirmation(data)
        elif confirmation_type == "sqlmap_execute":
            self._handle_sqlmap_confirmation(data)
        else:
            # Unknown type, skip by default
            CONFIRMATION_MANAGER.provide_result({"action": "skip"})
    
    def _parse_user_intent(self, user_input: str) -> str:
        """Parse user input to determine intent: 'execute', 'skip', or 'modify'."""
        user_lower = user_input.lower().strip()
        
        # Confirm/Execute keywords (multi-language)
        confirm_keywords = [
            'yes', 'y', 'ok', 'confirm', 'run', 'execute', 'go', 'continue',
            '是', '好', '确定', '执行', '继续', '可以', '行', '对',
            'はい', '実行', '続行',
            'oui', 'ja', 'si'
        ]
        
        # Skip/Cancel keywords (multi-language)
        skip_keywords = [
            'no', 'n', 'skip', 'cancel', 'stop', 'abort',
            '不', '否', '跳过', '取消', '停止', '不要',
            'いいえ', 'スキップ', 'キャンセル',
            'non', 'nein'
        ]
        
        if user_lower in confirm_keywords or user_input.strip() == '':
            return 'execute'
        elif user_lower in skip_keywords:
            return 'skip'
        else:
            return 'modify'
    
    def _handle_param_list_confirmation(self, data: Dict[str, Any]):
        """Handle confirmation for the parameter list before testing."""
        params = data.get("params", [])
        param_count = data.get("param_count", 0)
        
        self.console.print(f"\n[bold cyan]📋 Found [yellow]{param_count}[/yellow] parameters to test[/]")
        self.console.print("[dim]Press Enter to start testing, or describe changes (e.g., 'skip User-Agent')[/]")
        
        try:
            user_input = self._get_user_input("Start testing?").strip()
            intent = self._parse_user_intent(user_input)
            
            if intent == 'execute':
                CONFIRMATION_MANAGER.provide_result({"action": "execute"})
            elif intent == 'skip':
                CONFIRMATION_MANAGER.provide_result({"action": "skip"})
            else:
                CONFIRMATION_MANAGER.provide_result({
                    "action": "modify",
                    "user_input": user_input
                })
        except KeyboardInterrupt:
            CONFIRMATION_MANAGER.provide_result({"action": "skip"})
    
    def _handle_sqlmap_confirmation(self, data: Dict[str, Any]):
        """Handle confirmation for executing a SQLMap command."""
        command = data.get("command", "")
        param = data.get("param", "")
        
        self.console.print(f"\n[bold cyan]📋 SQLMap command for [yellow]{param}[/yellow]:[/]")
        self.console.print(f"[green]{command}[/]")
        self.console.print("[dim]Press Enter to run, type 'skip' to skip, or provide a modified command[/]")
        
        try:
            user_input = self._get_user_input("Execute?").strip()
            intent = self._parse_user_intent(user_input)
            
            if intent == 'execute':
                CONFIRMATION_MANAGER.provide_result({"action": "execute"})
            elif intent == 'skip':
                CONFIRMATION_MANAGER.provide_result({"action": "skip"})
            else:
                # User provided a modified command
                CONFIRMATION_MANAGER.provide_result({
                    "action": "modify",
                    "modified_command": user_input
                })
        except KeyboardInterrupt:
            CONFIRMATION_MANAGER.provide_result({"action": "skip"})
    
    def _get_user_input(self, prompt_text: str = "") -> str:
        """Get user input with a simple prompt."""
        try:
            from prompt_toolkit import prompt as pt_prompt
            return pt_prompt(f"{prompt_text}> ", mouse_support=True)
        except:
            return input(f"{prompt_text}> ")
    
    def _show_intervention_menu(self):
        """Show intervention menu when Ctrl+C is pressed during test."""
        global _testing_in_progress, _pause_requested
        
        self._is_testing = False
        _testing_in_progress = False
        
        self.console.print("\n")
        self.console.print(Panel(
            "[bold cyan]⏸ Test Paused[/]\n\n"
            "[1] Continue  - Resume testing\n"
            "[2] Skip      - Skip current parameter\n"
            "[3] Status    - Show current progress\n"
            "[4] Cost      - Show usage statistics\n"
            "[5] Stop      - Stop testing completely\n"
            "[Q] Quit      - Exit SQLiPecker",
            title="[yellow]Intervention Menu[/]",
            border_style="yellow"
        ))
        
        try:
            choice = input("Select option [1-5/Q]: ").strip().lower()
        except EOFError:
            choice = '5'
        
        if choice == '1' or choice == 'c':
            self.console.print("[green]▶ Resuming test...[/]")
            self._cmd_test([])
        elif choice == '2' or choice == 's':
            try:
                param = input("Enter parameter to skip: ").strip()
            except EOFError:
                param = ''
            if param:
                self.task_memory.skip_param(param)
                self.console.print(f"[green]✓ Skipped: {param}[/]")
            self._cmd_test([])
        elif choice == '3':
            self._cmd_status([])
            self._show_intervention_menu()  # Show menu again
        elif choice == '4':
            self._cmd_cost([])
            self._show_intervention_menu()  # Show menu again
        elif choice == '5':
            self.console.print("[yellow]⏹ Test stopped.[/]")
        elif choice == 'q':
            self.console.print("[green]Goodbye! 👋[/]")
            self.running = False
        else:
            self.console.print("[yellow]Invalid option. Test stopped.[/]")
    
    def _cmd_pause(self, args: List[str]) -> bool:
        """Pause current test."""
        global _pause_requested
        
        if not _testing_in_progress:
            self.console.print("[yellow]No test in progress to pause.[/]")
            return True
        
        _pause_requested = True
        self.console.print("[yellow]⏸ Pause requested. Test will pause at next checkpoint...[/]")
        return True
    
    def _cmd_resume(self, args: List[str]) -> bool:
        """Resume paused test."""
        global _pause_requested
        
        if not self.task_memory.intervention_requested:
            self.console.print("[yellow]No paused test to resume.[/]")
            return True
        
        self.task_memory.clear_intervention()
        _pause_requested = False
        self.console.print("[green]▶ Resuming test...[/]")
        return self._cmd_test([])
    
    def _cmd_skip(self, args: List[str]) -> bool:
        """Skip a parameter."""
        if not args:
            self.console.print("[yellow]Usage: /skip <parameter_name>[/]")
            return True
        
        param = args[0]
        self.task_memory.skip_param(param)
        self.console.print(f"[green]✓ Skipped parameter: {param}[/]")
        return True
    
    def _cmd_model(self, args: List[str]) -> bool:
        """View or change model."""
        if not args:
            self.console.print(f"[cyan]Current model:[/] {self.model}")
            self.console.print(f"[cyan]Reasoning model:[/] {self.reasoning_model}")
            self.console.print(f"[cyan]General model:[/] {self.general_model}")
            return True
        
        new_model = args[0]
        self.model = new_model
        self.reasoning_model = new_model
        self.general_model = new_model
        self._llm = None
        
        self.console.print(f"[green]✓ Model changed to: {new_model}[/]")
        return True
    
    def _cmd_models(self, args: List[str]) -> bool:
        """List available models."""
        table = Table(title="Available Models", show_header=True)
        table.add_column("Model", style="cyan")
        table.add_column("Type")
        table.add_column("Input $/1M", justify="right")
        table.add_column("Output $/1M", justify="right")
        table.add_column("Status")
        
        # Get pricing from GLOBAL_TRACKER
        model_list = [
            ("deepseek-chat", "DeepSeek"),
            ("deepseek-reasoner", "DeepSeek"),
            ("gpt-4o", "OpenAI"),
            ("gpt-4-turbo", "OpenAI"),
            ("gpt-3.5-turbo", "OpenAI"),
            ("claude-3-5-sonnet-20241022", "Anthropic"),
            ("gemini-pro", "Google"),
        ]
        
        for name, model_type in model_list:
            pricing = get_model_pricing(name)
            input_rate = pricing.get('input_cost_per_token', 0) * 1_000_000
            output_rate = pricing.get('output_cost_per_token', 0) * 1_000_000
            status = "✓ Active" if self.model.lower() == name.lower() else ""
            table.add_row(name, model_type, f"${input_rate:.2f}", f"${output_rate:.2f}", status)
        
        self.console.print(table)
        self.console.print("\n[dim]Use /model <name> to switch[/]")
        return True
    
    def _cmd_config(self, args: List[str]) -> bool:
        """View or edit configuration."""
        if not args:
            table = Table(title="Configuration", show_header=False)
            for key, value in [
                ("Model", self.model),
                ("Reasoning Model", self.reasoning_model),
                ("General Model", self.general_model),
                ("WAF Bypass", "Enabled" if self.use_waf else "Disabled"),
                ("Vote Agent", "Enabled" if self.use_vote_agent else "Disabled"),
                ("Auto Mode", "Enabled" if self.auto_mode else "Disabled (manual confirmation)"),
                ("Target URL", self.current_url or "Not set"),
                ("Session ID", self.session_id),
            ]:
                table.add_row(f"[cyan]{key}[/]", str(value))
            self.console.print(table)
            return True
        
        if len(args) >= 2:
            key, value = args[0].lower(), ' '.join(args[1:])
            
            if key == "model":
                return self._cmd_model([value])
            elif key == "waf":
                self.use_waf = value.lower() in ('on', 'true', '1', 'yes', 'enabled')
                self.console.print(f"[green]WAF Bypass: {'Enabled' if self.use_waf else 'Disabled'}[/]")
            else:
                self.console.print(f"[red]Unknown config key: {key}[/]")
        
        return True
    
    def _cmd_waf(self, args: List[str]) -> bool:
        """Toggle WAF bypass."""
        if not args:
            self.console.print(f"[cyan]WAF Bypass:[/] {'Enabled' if self.use_waf else 'Disabled'}")
            return True
        
        self.use_waf = args[0].lower() in ('on', 'true', '1', 'yes', 'enabled')
        self.console.print(f"[green]WAF Bypass: {'Enabled' if self.use_waf else 'Disabled'}[/]")
        return True
    
    def _cmd_vote(self, args: List[str]) -> bool:
        """Toggle vote agent."""
        if not args:
            self.console.print(f"[cyan]Vote Agent:[/] {'Enabled' if self.use_vote_agent else 'Disabled'}")
            return True
        
        self.use_vote_agent = args[0].lower() in ('on', 'true', '1', 'yes', 'enabled')
        self.console.print(f"[green]Vote Agent: {'Enabled' if self.use_vote_agent else 'Disabled'}[/]")
        return True
    
    def _cmd_auto(self, args: List[str]) -> bool:
        """Toggle auto mode."""
        if not args:
            self.console.print(f"[cyan]Auto Mode:[/] {'Enabled' if self.auto_mode else 'Disabled (manual confirmation)'}")
            self.console.print("[dim]When disabled, you will be asked to confirm each parameter test and SQLMap command.[/]")
            return True
        
        self.auto_mode = args[0].lower() in ('on', 'true', '1', 'yes', 'enabled')
        self.console.print(f"[green]Auto Mode: {'Enabled' if self.auto_mode else 'Disabled (manual confirmation)'}[/]")
        return True
    
    def _cmd_cost(self, args: List[str]) -> bool:
        """Show precise usage statistics and costs using official API pricing."""
        # Get summary from GLOBAL_TRACKER
        summary = GLOBAL_TRACKER.get_summary()
        
        # Format duration
        duration = summary['duration_seconds']
        if duration < 60:
            duration_str = f"{duration:.0f}s"
        elif duration < 3600:
            mins = int(duration // 60)
            secs = int(duration % 60)
            duration_str = f"{mins}m {secs}s"
        else:
            hours = int(duration // 3600)
            mins = int((duration % 3600) // 60)
            duration_str = f"{hours}h {mins}m"
        
        # Session summary panel
        session_panel = Panel(
            f"[bold]Session ID:[/] {summary['session_id']}\n"
            f"[bold]Duration:[/] {duration_str}\n"
            f"[bold]API Calls:[/] {summary['total']['api_calls']}\n"
            f"[bold]Input Tokens:[/] {summary['total']['input_tokens']:,}\n"
            f"[bold]Output Tokens:[/] {summary['total']['output_tokens']:,}\n"
            f"[bold]Total Tokens:[/] {summary['total']['total_tokens']:,}\n"
            f"[bold]Total Cost:[/] [yellow]{GLOBAL_TRACKER.format_cost(summary['total']['cost_usd'])}[/]\n"
            f"[bold]Cache Hit Rate:[/] {summary['cache']['hit_rate_percent']:.1f}%",
            title="[cyan]📊 Session Usage (Precise Tracking)[/cyan]",
            border_style="cyan"
        )
        
        # Agent breakdown table
        agent_table = Table(title="Usage by Agent", show_header=True)
        agent_table.add_column("Agent", style="cyan")
        agent_table.add_column("Input", justify="right")
        agent_table.add_column("Output", justify="right")
        agent_table.add_column("Calls", justify="right")
        agent_table.add_column("Cost", justify="right")
        
        for agent, usage in summary["by_agent"].items():
            agent_table.add_row(
                agent,
                f"{usage['input_tokens']:,}",
                f"{usage['output_tokens']:,}",
                str(usage['calls']),
                GLOBAL_TRACKER.format_cost(usage['cost'])
            )
        
        # Model breakdown table
        model_table = Table(title="Usage by Model", show_header=True)
        model_table.add_column("Model", style="magenta")
        model_table.add_column("Input", justify="right")
        model_table.add_column("Output", justify="right")
        model_table.add_column("Cost", justify="right")
        
        for model, usage in summary["by_model"].items():
            model_table.add_row(
                model,
                f"{usage['input_tokens']:,}",
                f"{usage['output_tokens']:,}",
                GLOBAL_TRACKER.format_cost(usage['cost'])
            )
        
        self.console.print(session_panel)
        self.console.print(agent_table)
        self.console.print(model_table)
        
        # Show current model pricing info
        pricing = get_model_pricing(self.model)
        if pricing.get('input_cost_per_token', 0) > 0:
            input_rate = pricing.get('input_cost_per_token', 0) * 1_000_000
            output_rate = pricing.get('output_cost_per_token', 0) * 1_000_000
            cache_rate = pricing.get('cache_read_input_token_cost', 0) * 1_000_000
            self.console.print(f"\n[dim]Current model: {self.model}")
            self.console.print(f"[dim]Pricing: ${input_rate:.2f}/1M input, ${output_rate:.2f}/1M output")
            if cache_rate > 0:
                self.console.print(f"[dim]Cache read: ${cache_rate:.2f}/1M (discounted)[/]")
        else:
            self.console.print(f"\n[dim]Current model: {self.model} (local/free - no cost)[/]")
        
        return True
    
    def _cmd_history(self, args: List[str]) -> bool:
        """Show test history."""
        if not self.test_history:
            self.console.print("[yellow]No test history yet.[/]")
            return True
        
        table = Table(title="Test History", show_header=True)
        table.add_column("#", style="dim")
        table.add_column("URL", style="cyan")
        table.add_column("Status")
        table.add_column("Duration")
        table.add_column("Time")
        
        for i, test in enumerate(self.test_history[-10:], 1):
            url_short = test['url'][:40] + "..." if len(test['url']) > 40 else test['url']
            status_color = "green" if test['status'] == 'success' else "yellow"
            duration = f"{test.get('duration', 0):.1f}s"
            test_time = datetime.datetime.fromtimestamp(test['timestamp']).strftime('%H:%M:%S')
            
            table.add_row(
                str(i),
                url_short,
                f"[{status_color}]{test['status']}[/{status_color}]",
                duration,
                test_time
            )
        
        self.console.print(table)
        return True
    
    def _cmd_status(self, args: List[str]) -> bool:
        """Show session status."""
        table = Table(title="Session Status", show_header=False)
        for key, value in [
            ("Session ID", self.session_id),
            ("Target URL", self.current_url or "Not set"),
            ("Model", self.model),
            ("WAF Bypass", "Enabled" if self.use_waf else "Disabled"),
            ("Vote Agent", "Enabled" if self.use_vote_agent else "Disabled"),
            ("Tests Run", str(len(self.test_history))),
            ("Total Cost", GLOBAL_TRACKER.format_cost(GLOBAL_TRACKER.total_cost)),
        ]:
            table.add_row(f"[cyan]{key}[/]", str(value))
        self.console.print(table)
        
        # Show task memory status
        if self.task_memory.current_phase != "idle":
            self.console.print(f"\n[bold]Current Task:[/]")
            self.console.print(f"  Phase: {self.task_memory.current_phase}")
            if self.task_memory.current_param:
                self.console.print(f"  Testing: {self.task_memory.current_param}")
            if self.task_memory.pending_params:
                self.console.print(f"  Pending: {', '.join(self.task_memory.pending_params)}")
            if self.task_memory.tested_params:
                self.console.print(f"  Tested: {', '.join(self.task_memory.tested_params)}")
        
        return True
    
    def _cmd_clear(self, args: List[str]) -> bool:
        """Clear screen."""
        os.system('cls' if os.name == 'nt' else 'clear')
        self.display_banner()
        return True
    
    def _cmd_shell(self, args: List[str]) -> bool:
        """Execute shell command."""
        if not args:
            self.console.print("[dim]Usage: $ <command>[/]")
            return True
        
        import subprocess
        cmd = ' '.join(args)
        
        try:
            process = subprocess.Popen(
                cmd, shell=True, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, universal_newlines=True
            )
            
            for line in iter(process.stdout.readline, ''):
                print(line, end='')
            
            process.wait()
            
        except KeyboardInterrupt:
            process.terminate()
            self.console.print("\n[yellow]Command interrupted[/]")
        except Exception as e:
            self.console.print(f"[red]Error: {e}[/]")
        
        return True
    
    def _cmd_quit(self, args: List[str]) -> bool:
        """Exit REPL."""
        self.running = False
        return False
    
    def register_default_commands(self):
        """Register all default commands."""
        commands = [
            ('/help', self._cmd_help, "Show help"),
            ('/h', self._cmd_help, "Show help"),
            ('/url', self._cmd_url, "Set target URL"),
            ('/u', self._cmd_url, "Set target URL"),
            ('/test', self._cmd_test, "Run SQL injection test"),
            ('/t', self._cmd_test, "Run test"),
            ('/pause', self._cmd_pause, "Pause current test"),
            ('/resume', self._cmd_resume, "Resume paused test"),
            ('/skip', self._cmd_skip, "Skip parameter"),
            ('/model', self._cmd_model, "View/change model"),
            ('/m', self._cmd_model, "View/change model"),
            ('/models', self._cmd_models, "List models"),
            ('/config', self._cmd_config, "View config"),
            ('/cfg', self._cmd_config, "View config"),
            ('/waf', self._cmd_waf, "Toggle WAF"),
            ('/vote', self._cmd_vote, "Toggle vote agent"),
            ('/auto', self._cmd_auto, "Toggle auto mode"),
            ('/cost', self._cmd_cost, "Show usage stats"),
            ('/usage', self._cmd_cost, "Show usage stats"),
            ('/history', self._cmd_history, "Show test history"),
            ('/status', self._cmd_status, "Show status"),
            ('/clear', self._cmd_clear, "Clear screen"),
            ('/cls', self._cmd_clear, "Clear screen"),
            ('/shell', self._cmd_shell, "Shell command"),
            ('/quit', self._cmd_quit, "Exit REPL"),
            ('/q', self._cmd_quit, "Exit REPL"),
            ('/exit', self._cmd_quit, "Exit REPL"),
        ]
        
        for name, handler, desc in commands:
            self.commands[name] = {'handler': handler, 'description': desc}
    
    # ==================== Main Loop ====================
    
    def process_input(self, user_input: str) -> bool:
        """Process user input."""
        global _interrupt_count
        
        # Handle None input (from Ctrl+D or empty)
        if user_input is None:
            return True
        
        user_input = user_input.strip()
        _interrupt_count = 0
        
        if not user_input:
            return True
        
        # Check for slash commands
        if user_input.startswith('/'):
            try:
                parts = shlex.split(user_input)
            except ValueError:
                parts = user_input.split()
            
            command = parts[0].lower()
            args = parts[1:] if len(parts) > 1 else []
            
            if command in self.commands:
                cmd_info = self.commands[command]
                handler = cmd_info['handler'] if isinstance(cmd_info, dict) else cmd_info
                return handler(args)
            else:
                self.console.print(f"[red]Unknown command: {command}[/]")
                self.console.print("[dim]Type /help for available commands[/]")
                return True
        
        # Check for shell command
        if user_input.startswith('$'):
            return self._cmd_shell([user_input[1:].strip()])
        
        # Natural language processing
        intent = self._detect_intent(user_input)
        
        # Extract and set URL if found
        if intent["url"]:
            self.current_url = intent["url"]
            self.console.print(f"[green]✓ Target set:[/] {self.current_url}")
        
        # Check for intervention intents
        if intent["has_pause_intent"] and _testing_in_progress:
            return self._cmd_pause([])
        
        if intent["has_skip_intent"]:
            # Try to extract parameter name
            words = user_input.split()
            for word in words:
                if word.lower() not in ['skip', '跳过', 'the', 'parameter', 'param']:
                    return self._cmd_skip([word])
            self.console.print("[yellow]Specify parameter to skip: /skip <param>[/]")
            return True
        
        # Check for cost intent
        if intent["has_cost_intent"]:
            return self._cmd_cost([])
        
        # Check for exit intent
        if intent["has_exit_intent"]:
            self.console.print("[green]Goodbye! 👋[/]")
            self.running = False
            return False
        
        # Auto-run test if URL found in input (direct testing)
        if intent["url"] and (intent["has_test_intent"] or True):
            # If URL was extracted, auto-start test
            text_lower = user_input.lower()
            skip_keywords = ["help", "帮助", "怎么", "how", "what", "什么", "config", "设置"]
            if not any(kw in text_lower for kw in skip_keywords):
                # Auto-start test when URL is present
                return self._cmd_test([])
        
        # Get LLM response for other queries
        with self.console.status("[bold blue]Thinking...[/]", spinner="dots"):
            response = self._chat_with_llm(user_input)
        
        self.console.print(f"\n[bold cyan]SQLiPecker:[/] {response}\n")
        
        # Display usage after LLM interaction
        self._display_usage_summary()
        
        return True
    
    def run(self):
        """Run the main REPL loop."""
        global _interrupt_count, _testing_in_progress
        
        self.register_default_commands()
        self.display_banner()
        
        completer = CommandCompleter(self.commands)
        kb = KeyBindings()
        
        @kb.add('c-c')
        def _(event):
            global _interrupt_count, _last_interrupt_time, _testing_in_progress
            
            if _testing_in_progress:
                # During testing, set pause flag
                _pause_requested = True
                event.app.current_buffer.text = ""
                return
            
            current_time = time.time()
            
            if current_time - _last_interrupt_time < 1.5:
                self.console.print("\n[green]Goodbye! 👋[/]")
                event.app.exit()
                self.running = False
                return
            
            _interrupt_count += 1
            _last_interrupt_time = current_time
            event.app.current_buffer.text = ""
            self.console.print("\n[yellow]Press Ctrl+C again to exit, or type /quit[/]")
        
        @kb.add('c-d')
        def _(event):
            self.console.print("\n[green]Goodbye! 👋[/]")
            self.running = False
            event.app.exit()
        
        @kb.add('c-l')
        def _(event):
            os.system('cls' if os.name == 'nt' else 'clear')
        
        while self.running:
            try:
                # Show SQLiPecker> prompt
                prompt_text = HTML('<ansicyan><b>SQLiPecker</b></ansicyan>> ')
                
                user_input = pt_prompt(
                    prompt_text,
                    history=FileHistory(str(self.history_file)),
                    auto_suggest=AutoSuggestFromHistory(),
                    completer=completer,
                    key_bindings=kb,
                    style=Style.from_dict({'prompt': 'bold cyan'})
                )
                
                should_continue = self.process_input(user_input)
                
                if not should_continue:
                    break
                    
            except KeyboardInterrupt:
                if self._is_testing:
                    # Show intervention menu when Ctrl+C during test
                    self._show_intervention_menu()
                else:
                    self.console.print("\n[yellow]Press Ctrl+D or type /quit to exit[/]")
                continue
                
            except EOFError:
                self.console.print("\n[green]Goodbye! 👋[/]")
                break
                
            except Exception as e:
                self.console.print(f"[red]Error: {e}[/]")
                continue
        
        # Final usage summary
        self.console.print("\n[dim]Session ended. Final stats:[/]")
        self._display_usage_summary()
        self.console.print("[dim]Thank you for using SQLiPecker![/]")


def run_interactive(**kwargs):
    """Run SQLiPecker in interactive REPL mode."""
    repl = SQLiPeckerREPL(**kwargs)
    repl.run()
    return repl


if __name__ == "__main__":
    run_interactive()
