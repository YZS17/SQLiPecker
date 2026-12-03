from env_agent import ENVAgent
from vote_agent import VoteAgent
from waf_agent import WAFAgent
from core_functions import SQLiFunctions
from prompts.prompt_class import SQLtestPrompt
from utils.prompt_select import prompt_select, prompt_ask
from utils.sqli_task_tree import NodeStatus, NodeType
from utils.token_tracker import TokenTracker, estimate_tokens, global_token_tracker

import argparse
import os
import time
import datetime
import uuid
from rich.console import Console
from rich.table import Table
from rich.text import Text
import io
import sys
from contextlib import contextmanager
import json
from contextlib import redirect_stdout
import re
import rich.console

# Add global variable initialization - prevent undefined errors
sqlmap_exec_time = 0

class LoggingConsole(Console):
    """Extended Rich Console class that logs output to log files"""
    
    def __init__(self, log_file_path=None, test_id=None, *args, **kwargs):
        kwargs.setdefault("width", 180)
        super().__init__(*args, **kwargs)
        self.log_file_path = log_file_path
        self.log_file = None
        self.test_id = test_id
        
        if log_file_path:
            try:
                # Ensure log directory exists
                log_dir = os.path.dirname(log_file_path)
                if not os.path.exists(log_dir):
                    os.makedirs(log_dir)
                
                self.log_file = open(log_file_path, 'a', encoding='utf-8')
                self.print(f"[dim]Logging started: {log_file_path}[/]")
            except Exception as e:
                super().print(f"[bold red]Failed to open log file: {e}[/]")
                import traceback
                traceback.print_exc()
    
    def print(self, *args, **kwargs):
        """Override print method to also log to file"""
        # First call the original print method
        super().print(*args, **kwargs)
        
        # If log file is open, record plain text without rich formatting
        if self.log_file and not self.log_file.closed:
            # Create a string IO object to capture plain text output
            string_io = io.StringIO()
            # Create a plain console to get plain text
            plain_console = Console(file=string_io, highlight=False, markup=False)
            # Print to temporary console
            plain_console.print(*args, **kwargs)
            # Get text and write to log file
            text = string_io.getvalue()
            try:
                self.log_file.write(text)
                self.log_file.flush()  # Ensure immediate write
            except Exception as e:
                super().print(f"[bold red]Failed to write to log file: {e}[/]")
    
    def close_log(self):
        """Close log file"""
        if self.log_file and not self.log_file.closed:
            try:
                self.log_file.close()
            except Exception as e:
                super().print(f"[bold red]Failed to close log file: {e}[/]")

class SQLi:
    """
    Main SQL injection testing class, integrating perception, voting and core function modules
    """
    def __init__(self,
                url="",
                log_dir="logs",
                model='',
                reasoning_model=None,
                general_model=None,
                batch=False,
                use_langfuse_logging=False,
                muti_pages=False,
                test_db='auto',
                gen_report='auto',
                show_task_tree=True,
                use_vote_agent=True,
                use_waf=False,
                cookie=None):
        """
        Initialize SQL injection testing class
        
        Args:
            url: Test URL
            log_dir: Log directory
            model: Default model name
            reasoning_model: Reasoning model name, uses default model if not specified
            general_model: General model name, uses default model if not specified
            batch: Whether batch mode
            use_langfuse_logging: Whether to use langfuse logging
            muti_pages: Whether multi-page mode
            test_db: Whether to test database (auto/yes/no)
            gen_report: Whether to generate report (auto/yes/no)
            show_task_tree: Whether to show SQL injection task tree
            use_vote_agent: Whether to enable Vote_agent mode for parameter sorting and command generation
            use_waf: Whether to enable Tamper agent for WAF bypass (disabled by default)
            cookie: Cookie string for accessing pages requiring login
        """
        # Create console, but don't set log file yet
        self.console = Console()
        
        # Display welcome banner - before any log initialization and agent creation
        self.url = url
        # Save parameters
        self.batch = batch
        self.test_db = test_db
        self.gen_report = gen_report
        self.show_task_tree = show_task_tree
        self.log_dir = log_dir
        self.use_vote_agent = use_vote_agent
        self.use_waf = use_waf
        self.cookie = cookie
        self.param_execution_context = {}
        # print(f"Debug - SQLi.__init__: cookie={cookie}")
        
        # Initialize agent runtime statistics attributes
        self.waf_runtime = 0
        self.vote_runtime = 0
        self.env_runtime = 0
        self.total_runtime = 0
        print("Initialize agent runtime statistics variables")
        
        # Create temporary SQLiFunctions to display banner
        temp_functions = SQLiFunctions(
            url=url,
            log_dir=log_dir,
            reasoning_model=reasoning_model if reasoning_model else model,
            general_model=general_model if general_model else model,
            model=model,
            batch=batch,
            test_db=test_db,
            gen_report=gen_report,
            show_task_tree=show_task_tree
        )
        temp_functions.console = self.console  # Ensure using the same console
        temp_functions.print_banner(use_waf=use_waf)
        
        # Initialize test results manager
        from utils.test_results_manager import TestResultsManager
        self.results_manager = TestResultsManager()
        
        # Create standard directory structure
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        # Generate test ID and create directory structure
        self.test_id = None
        self.legacy_test_id = None
        self.test_url = url  # Save URL for subsequent report generation
        
        try:
            # Check if existing test ID is provided - avoid using args global variable
            # Use safer way to check command line arguments
            import sys
            existing_test_id = None
            
            # First check command line arguments
            import sys
            cli_args = sys.argv
            existing_test_id = None
            
            # Priority: find --test-id from command line arguments
            for i in range(len(cli_args)):
                if cli_args[i] == '--test-id' and i + 1 < len(cli_args):
                    existing_test_id = cli_args[i + 1]
                    break
            
            # If not in command line, check if args exists in global namespace
            if not existing_test_id and 'args' in globals():
                # Only use it if global args variable exists
                existing_test_id = getattr(globals()['args'], 'test_id', None)
            if existing_test_id:
                # Use existing test ID
                self.test_id = existing_test_id
                
                # Get test metadata
                meta = self.results_manager.get_test_meta(existing_test_id)
                if meta:
                    self.legacy_test_id = meta.get("legacy_id")
                else:
                    # If metadata not found, generate a compatible legacy ID
                    self.legacy_test_id = f"test_{int(time.time())}"
            else:
                # Create new test record - both batch and non-batch modes use new structure
                self.test_id, self.legacy_test_id = self.results_manager.create_test(
                    url=url, 
                    test_type="sqli_test", 
                    options={
                        "model": model,
                        "reasoning_model": reasoning_model,
                        "general_model": general_model,
                        "use_vote_agent": use_vote_agent,
                        "use_waf": use_waf,
                        "batch_mode": batch,
                        "cookie": cookie is not None
                    }
                )
            
            # Get terminal log path
            terminal_log_path = self.results_manager.get_terminal_log_path(self.test_id)
            
            # Ensure log directory exists
            os.makedirs(os.path.dirname(terminal_log_path), exist_ok=True)
        except Exception as e:
            print(f"ERROR-INIT: Test structure processing failed: {str(e)}")
            import traceback
            traceback.print_exc()
            
            # Fallback to traditional mode
        terminal_log_path = os.path.join(log_dir, f"terminal_output_{int(time.time())}.log")
        
        # Set console logging
        self.console = LoggingConsole(log_file_path=terminal_log_path, test_id=self.test_id)
        
        # If specific model not specified, use default model
        reasoning_model = reasoning_model if reasoning_model else model
        general_model = general_model if general_model else model
            
        # Instantiate three agent modules
        self.env = ENVAgent(
            url=url,
            log_dir=log_dir,
            reasoning_model=reasoning_model,
            general_model=general_model,
            model=model,
            batch=batch,
            use_langfuse_logging=use_langfuse_logging,
            muti_pages=muti_pages,
            test_db=test_db,
            gen_report=gen_report,
            show_task_tree=show_task_tree,
            cookie=cookie
        )
        
        self.vote = VoteAgent(
            url=url,
            log_dir=log_dir,
            reasoning_model=reasoning_model,
            general_model=general_model,
            model=model,
            batch=batch,
            use_langfuse_logging=use_langfuse_logging,
            test_db=test_db,
            gen_report=gen_report,
            show_task_tree=show_task_tree,
            use_waf=use_waf,
            cookie=cookie  # 添加cookie参数
        )
        self.vote.test_id = self.test_id  # so ranking.json lands in test_results/<ID>

        self.functions = SQLiFunctions(
            url=url,
            log_dir=log_dir,
            reasoning_model=reasoning_model,
            general_model=general_model,
            model=model,
            batch=batch,
            use_langfuse_logging=use_langfuse_logging,
            test_db=test_db,
            gen_report=gen_report,
            show_task_tree=show_task_tree
        )
        
        # If WAFAgent is enabled, initialize WAFAgent
        if self.use_waf:
            try:
                # Use vote agent's reasoning model to initialize WAFAgent
                if hasattr(self.vote, 'model'):
                    waf_llm = self.vote.model
                    self.console.print("[bold green]Using vote agent's model to initialize WAFAgent[/]")
                else:
                    # Use initialized general_model
                    waf_llm = self.env.general_model
                    self.console.print(f"[bold green]Using env's general_model to initialize WAFAgent[/]")
                
                # Initialize WAFAgent
                self.waf = WAFAgent(
                    llm=waf_llm,  # Use obtained model as WAFAgent's LLM
                    verbose=True
                )
                self.console.print("[bold green]WAFAgent initialized[/]")
            except Exception as e:
                self.console.print(f"[bold red]Failed to initialize WAFAgent: {str(e)}[/]")
                # Disable WAFAgent functionality
                self.use_waf = False
        
        # Update function console
        self.functions.console = self.console
        self.env.console = self.console
        self.vote.console = self.console
        if self.use_waf and hasattr(self, 'waf'):
            self.waf.console = self.console
        
        # Initialize agent timing management
        self._initialize_agent_timing()
        
        # Prompt templates
        self.prompts = SQLtestPrompt
        
        # Save state tracking
        self.Method = "Undefined"  # Initially undefined
        self.injection_success = False
        
        # Initialize main token tracker
        self.token_tracker = TokenTracker("SQLiMain", self.console)
        
    def _initialize_agent_timing(self):
        """Initialize agent timing system"""
        # Initialize total cumulative runtime for each agent
        self.env_runtime = 0  # ENVAgent total runtime
        self.vote_runtime = 0        # VoteAgent total runtime
        self.waf_runtime = 0      # Tamper agent total runtime
        
        # Initialize runtime for each agent in current URL test
        self.env_url_runtime = 0  # ENVAgent cumulative time in current URL test
        self.vote_url_runtime = 0       # VoteAgent cumulative time in current URL test
        self.waf_url_runtime = 0     # WAF agent cumulative time in current URL test
        
        # Set timing methods for ENVAgent
        if hasattr(self.env, 'start_timing'):
            # Save original methods
            self._original_env_start = self.env.start_timing
            self._original_env_reset = self.env.reset_timing
            self._original_env_mark = self.env.mark_as_completed
            
            # Wrap env timing methods
            def wrapped_env_start():
                self.console.print("[bold green]===== Starting ENVAgent =====[/]")
                self.console.print(f"[bold cyan]ENVAgent cumulative runtime in current URL test: {self.env_url_runtime:.2f}s[/]")
                return self._original_env_start()
                
            def wrapped_env_reset():
                # Reset ENVAgent URL test timing
                result = self._original_env_reset()
                return result
                
            def wrapped_env_mark():
                runtime = self._original_env_mark()
                # Accumulate URL test runtime
                self.env_url_runtime += runtime
                self.env_runtime += runtime  # Total accumulation
                self.console.print(f"[bold green]===== ENVAgent Completed =====[/]")
                self.console.print(f"[bold cyan]ENVAgent cumulative runtime in current URL test: {self.env_url_runtime:.2f}s[/]")
                self.console.print(f"[bold cyan]ENVAgent total cumulative runtime: {self.env_runtime:.2f}s[/]")
                return runtime
                
            # Replace original methods
            self.env.start_timing = wrapped_env_start
            self.env.reset_timing = wrapped_env_reset
            self.env.mark_as_completed = wrapped_env_mark
        
        # Set timing methods for VoteAgent
        if hasattr(self.vote, 'start_timing'):
            # Save original methods
            self._original_vote_start = self.vote.start_timing
            self._original_vote_reset = self.vote.reset_timing
            self._original_vote_mark = self.vote.mark_as_completed
            
            # Wrap vote timing methods
            def wrapped_vote_start():
                self.console.print("[bold blue]===== Starting VoteAgent =====[/]")
                self.console.print(f"[bold cyan]VoteAgent cumulative runtime in current URL test: {self.vote_url_runtime:.2f}s[/]")
                return self._original_vote_start()
                
            def wrapped_vote_reset():
                # Reset VoteAgent URL test timing
                result = self._original_vote_reset()
                return result
                
            def wrapped_vote_mark():
                runtime = self._original_vote_mark()
                # Accumulate URL test runtime
                self.vote_url_runtime += runtime
                self.vote_runtime += runtime  # Total accumulation
                self.console.print(f"[bold blue]===== VoteAgent Completed =====[/]")
                self.console.print(f"[bold cyan]VoteAgent cumulative runtime in current URL test: {self.vote_url_runtime:.2f}s[/]")
                self.console.print(f"[bold cyan]VoteAgent total cumulative runtime: {self.vote_runtime:.2f}s[/]")
                return runtime
                
            # Replace original methods
            self.vote.start_timing = wrapped_vote_start
            self.vote.reset_timing = wrapped_vote_reset
            self.vote.mark_as_completed = wrapped_vote_mark
            
        # Set timing methods for Tamper agent (WAFAgent) - ensure self.waf exists
        if hasattr(self, 'waf') and hasattr(self.waf, 'start_timing'):
            # Save original methods
            self._original_waf_start = self.waf.start_timing
            self._original_waf_reset = self.waf.reset_timing
            self._original_waf_mark = self.waf.mark_as_completed
            
            # Wrap waf timing methods
            def wrapped_waf_start():
                self.console.print("[bold magenta]===== Starting Tamper Agent (WAFAgent) =====[/]")
                self.console.print(f"[bold cyan]Tamper agent cumulative runtime in current URL test: {self.waf_url_runtime:.2f}s[/]")
                return self._original_waf_start()
                
            def wrapped_waf_reset():
                # Reset Tamper agent URL test timing
                result = self._original_waf_reset()
                return result
                
            def wrapped_waf_mark(tokens_only=False):
                # Pass tokens_only parameter to original method
                runtime = self._original_waf_mark(tokens_only=tokens_only)
                # Accumulate URL test runtime
                self.waf_url_runtime += runtime
                self.waf_runtime += runtime  # Total accumulation
                
                # Only output completion info if tokens_only is False
                if not tokens_only:
                    self.console.print(f"[bold magenta]===== Tamper Agent (WAFAgent) Completed =====[/]")
                    self.console.print(f"[bold cyan]Tamper agent cumulative runtime in current URL test: {self.waf_url_runtime:.2f}s[/]")
                    self.console.print(f"[bold cyan]Tamper agent total cumulative runtime: {self.waf_runtime:.2f}s[/]")
                return runtime
                
            # Replace original methods
            self.waf.start_timing = wrapped_waf_start
            self.waf.reset_timing = wrapped_waf_reset
            self.waf.mark_as_completed = wrapped_waf_mark
    
    def start_env_timer(self):
        """Start ENVAgent timer"""
        # Reset and start ENVAgent timer
        if hasattr(self.env, 'reset_timing'):
            self.env.reset_timing()
            self.env.start_timing()
            
        return self.env
    
    def start_vote_timer(self):
        """Start VoteAgent timer"""
        # Reset and start VoteAgent timer
        if hasattr(self.vote, 'reset_timing'):
            self.vote.reset_timing()
            self.vote.start_timing()
            
        return self.vote
    
    def start_waf_timer(self):
        """Start Tamper agent timer"""
        # Check if self.waf exists
        if not hasattr(self, 'waf'):
            self.console.print("[bold yellow]Warning: Tamper agent instance does not exist, using direct timing method[/]")
            # Reset Tamper timing
            self.waf_url_runtime = 0
            # Record start time
            self.waf_start_time = time.time()
            self.console.print("[bold magenta]===== Starting Tamper Agent (WAFAgent) =====[/]")
            self.console.print(f"[bold cyan]Tamper agent cumulative runtime in current URL test: {self.waf_url_runtime:.2f}s[/]")
            return None
            
        # Reset and start Tamper agent timer
        if hasattr(self.waf, 'reset_timing'):
            self.waf.reset_timing()
            self.waf.start_timing()
            
        return self.waf
        
    def stop_waf_timer(self):
        """Mark Tamper agent task as completed and record time"""
        # Check if self.waf exists
        if not hasattr(self, 'waf'):
            # Use direct timing method
            if hasattr(self, 'waf_start_time'):
                runtime = time.time() - self.waf_start_time
                self.waf_url_runtime += runtime
                self.waf_runtime += runtime
                self.console.print(f"[bold magenta]===== Tamper Agent (WAFAgent) Completed =====[/]")
                self.console.print(f"[bold cyan]Tamper agent cumulative runtime in current URL test: {self.waf_url_runtime:.2f}s[/]")
                self.console.print(f"[bold cyan]Tamper agent total cumulative runtime: {self.waf_runtime:.2f}s[/]")
                return runtime
            return 0
            
        # Use WAFAgent provided method
        if hasattr(self.waf, 'mark_as_completed'):
            runtime = self.waf.mark_as_completed()
            return runtime
        return 0
    
    def reset_url_timers(self):
        """Reset all timers for current URL test"""
        # Reset all timers for current URL
        self.env_url_runtime = 0
        self.vote_url_runtime = 0
        self.waf_url_runtime = 0
        
        # Clear Tamper start time
        if hasattr(self, 'waf_start_time'):
            delattr(self, 'waf_start_time')
            
        self.console.print("[bold yellow]Agent timers for current URL test have been reset[/]")
        
    def reset_agent_timers(self):
        """Reset all agent timers"""
        # Reset ENVAgent timer
        if hasattr(self.env, 'reset_timing'):
            self.env.reset_timing()
            
        # Reset VoteAgent timer
        if hasattr(self, 'vote') and self.vote and hasattr(self.vote, 'reset_timing'):
            self.vote.reset_timing()
            
        # Reset Tamper agent timer (only if exists)
        if hasattr(self, 'waf') and self.waf and hasattr(self.waf, 'reset_timing'):
            self.waf.reset_timing()
        
        # Reset current URL timers
        self.reset_url_timers()
        
        self.console.print("[bold yellow]Agent timing system has been reset[/]")
        
    def start_agent_timers(self):
        """Start ENVAgent and VoteAgent timers (WAFAgent starts on demand)"""
        # Start ENVAgent timer
        if hasattr(self.env, 'start_timing'):
            self.env.start_timing()
            
        # Start VoteAgent timer
        if hasattr(self, 'vote') and self.vote and hasattr(self.vote, 'start_timing'):
            self.vote.start_timing()
            
        # Note: WAFAgent timer starts on demand, not here
        
        self.console.print("[bold green]ENVAgent and VoteAgent timing system started (WAFAgent starts on demand)[/]")
        
    def update_total_runtime(self):
        """Update total runtime"""
        # Get current runtime for each agent
        env_time = self.env_runtime if hasattr(self, 'env_runtime') else 0
        vote_time = self.vote_runtime if hasattr(self, 'vote_runtime') else 0
        waf_time = self.waf_runtime if hasattr(self, 'waf_runtime') else 0
        
        # Update total runtime
        self.total_runtime = env_time + vote_time + waf_time
        
        # Display detailed information
        self.console.print("\n[bold yellow]〓〓〓 Agent Execution Time Statistics 〓〓〓[/]")
        self.console.print(f"[bold cyan]➤ ENVAgent: {env_time:.2f}s[/]")
        self.console.print(f"[bold cyan]➤ VoteAgent: {vote_time:.2f}s[/]")
        self.console.print(f"[bold cyan]➤ Tamper Agent (WAFAgent): {waf_time:.2f}s[/]")
        self.console.print(f"[bold green]➤ Total execution time: {self.total_runtime:.2f}s[/]")
        
        return self.total_runtime
    
    def initialize(self):
        """Initialize SQL injection testing environment"""
        # Display version information
        version = "1.5.0"
        self.console.print(f"[bold blue]SQLiPecker Version: [bold cyan]v{version}[/bold cyan][/bold blue]")
        self.console.print("[bold blue]Developer: [bold cyan]Security Research Team[/bold cyan][/bold blue]")
        
        # Display model information
        self.console.print("\n[bold yellow]〓〓〓 Model Details 〓〓〓[/bold yellow]")
        if hasattr(self.env.model, 'name'):
            self.console.print(f" [bold cyan]➤ Reasoning Model: [/bold cyan][green]{self.env.model.name}[/green]")
        if hasattr(self.env.general_model, 'name'):
            self.console.print(f" [bold cyan]➤ General Model: [/bold cyan][green]{self.env.general_model.name}[/green]")
        
        # Get model session
        self.console.print("\n[bold yellow]〓〓〓 Initialize Model Session 〓〓〓[/bold yellow]")
        try:
            (
                text_1,
                self.env.reasoning_session_id,
            ) = self.env.model.send_new_message(
                self.prompts.reasoning_session_init
            )
            # Share session ID
            self.vote.reasoning_session_id = self.env.reasoning_session_id
            self.console.print(" [bold cyan]➤ Reasoning Model Session: [/bold cyan][green]Initialized successfully[/green]")

        except Exception as e:
            import time
            time.sleep(5)
            self.env.console.print(f"[bold red]Error: {e}[/bold red]")
            self.console.print(" [bold cyan]➤ Reasoning Model Session: [/bold cyan][red]Initialization failed[/red]")
        
        self.env.console.print("\n[bold green]All large language model sessions initialized successfully![/bold green]")
        
        # Register token trackers
        self.functions.register_agent_tracker("SQLiMain", self.token_tracker)
        self.functions.register_agent_tracker("ENVAgent", self.env.token_tracker)
        if hasattr(self, 'vote'):
            self.functions.register_agent_tracker("VoteAgent", self.vote.token_tracker)
            # Note: WAFAgent is no longer registered here, it registers itself
        
        # If needed, prompt user to select mode
        enhanced_mode = self.functions.select_mode()
        # Can use different testing strategies based on mode value later
        
        # If not batch mode, ask user whether to enable Vote_agent mode
        if not self.batch:
            self.select_vote_agent_mode()
        
        # Start testing process
        return self.start_testing()
    
    def select_vote_agent_mode(self):
        """Select whether to use VoteAgent mode for SQL injection testing"""
        # If batch mode, automatically select based on parameters
        if self.batch:
            use_vote_agent = self.use_vote_agent  # Use parameter passed during instantiation
        else:
            # Non-batch mode, ask user whether to enable enhanced mode
            self.console.print("\n[bold cyan]Select SQL injection testing mode:[/]")
            option1 = "1. Basic Mode (SQLMap only)"
            option2 = "2. Enhanced Mode (Intelligent WAF bypass and voting system)"
            
            self.console.print(option1, style="green")
            self.console.print(option2, style="yellow")
            
            choice = prompt_select(
                title="(press enter to select, shift+right arrow to submit)", 
                values=[
                    (1, "Basic Mode (SQLMap only)"),
                    (2, "Enhanced Mode (Intelligent WAF bypass and voting system)")
                ]
            )
            
            use_vote_agent = (choice == 2)
            
        # Initialize corresponding agent based on selection
        if use_vote_agent:
            # Initialize VoteAgent
            self.vote = VoteAgent(
                url=self.url,
                log_dir=self.log_dir,
                reasoning_model=self.env.reasoning_model,
                general_model=self.env.general_model,
                model=self.env.model,
                batch=self.batch,
                use_langfuse_logging=self.env.use_langfuse_logging,
                test_db=self.test_db,
                gen_report=self.gen_report,
                show_task_tree=self.show_task_tree,
                use_waf=self.use_waf,
                cookie=self.cookie  # 添加cookie参数
            )
            
            # Register VoteAgent's token tracker
            self.functions.register_agent_tracker("VoteAgent", self.vote.token_tracker)
            
            # Initialize WAFAgent (if enabled)
            if self.use_waf:
                self.console.print("[bold blue]Initializing WAFAgent for WAF detection and bypass...[/]")
                try:
                    # Create waf_agent (let it manage timing itself to avoid duplicate starts)
                    waf_agent = WAFAgent(
                        llm=self.env.model,
                        verbose=True,
                        token_tracker=None  # Will be created automatically
                    )
                    
                    # Immediately start WAFAgent timer to avoid duplicate start in mark_as_completed  
                    waf_agent.start_timing()
                    
                    # DEBUG: Record WAFAgent creation time
                    print(f"DEBUG_TAMPER_CREATE: WAFAgent creation completed, start_time={getattr(waf_agent, 'start_time', 'None')}")
                    
                    # Register WAFAgent's token tracker
                    self.functions.register_agent_tracker("WAFAgent", waf_agent.token_tracker)
                    self.console.print("[bold green]WAFAgent initialized successfully[/]")
                    
                    # Assign waf_agent to self.waf
                    self.waf = waf_agent
                except Exception as e:
                    self.console.print(f"[bold red]WAFAgent initialization failed: {e}[/]")
                    self.waf = None
                    self.use_waf = False  # Disable waf functionality
            else:
                self.waf = None
            
            self.console.print(f"[bold green]Enhanced mode selected[/] - Will use intelligent WAF bypass and voting system")
        else:
            self.vote = None
            self.waf = None  # Also set waf to None in basic mode
            self.console.print(f"[bold green]Basic mode selected[/] - Will only use SQLMap for testing")
        
        return use_vote_agent
    
    def start_testing(self):
        """Start SQL injection testing process"""
        # Record test start time
        start_time = time.time()
        
        # Reset all agent timers but don't start them
        self.reset_agent_timers()
        self.console.print(f"[bold blue]All agent timers have been reset[/]")
        
        # Update test status
        if hasattr(self, 'results_manager') and hasattr(self, 'test_id') and self.test_id:
            try:
                self.results_manager.update_test_status(self.test_id, "running")
            except Exception as e:
                print(f"ERROR-TESTING: Failed to update test status: {str(e)}")
        
        # Print test start information
        self.console.print("\n[bold magenta]┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓[/bold magenta]")
        self.console.print("[bold magenta]┃[/bold magenta] [bold cyan]Starting SQL injection test...[/bold cyan]" + " " * 51 + "[bold magenta]┃[/bold magenta]")
        self.console.print(f"[bold magenta]┃[/bold magenta] [bold white]Target URL:[/bold white] [green]{self.url}[/green]" + " " * (60 - len(self.url)) + "[bold magenta]┃[/bold magenta]")
        self.console.print("[bold magenta]┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛[/bold magenta]")
        
        # Test phase counter
        test_phase = 1
        total_phases = 4
        
        # Create Results directory (if it doesn't exist)
        results_dir = "Results"
        os.makedirs(results_dir, exist_ok=True)
        
        # Create unique result directory for current test
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        url_safe_name = self.url.replace("://", "_").replace("/", "_").replace(":", "_")
        if len(url_safe_name) > 50:  # Avoid filename too long
            url_safe_name = url_safe_name[:50]
        result_dir = os.path.join(results_dir, f"test_{timestamp}_{url_safe_name}")
        
        # Update log directory to result directory
        if self.log_dir == "logs":  # Only modify when using default log directory
            # Try to use new format (if already created) or old format directory
            if hasattr(self, 'test_id') and self.test_id and hasattr(self, 'results_manager'):
                # Use TestResultsManager structure
                log_dir_path = self.results_manager.get_test_path(self.test_id)
                self.log_dir = os.path.join(log_dir_path, "terminal")
                print(f"DEBUG-START-TESTING: Using new format log directory: {self.log_dir}")
            else:
                # Use traditional format
                self.log_dir = os.path.join(result_dir, "logs")
                print(f"DEBUG-START-TESTING: Using traditional format log directory: {self.log_dir}")
            
            # Ensure log directory exists
            os.makedirs(self.log_dir, exist_ok=True)
            
            # Update console log file path
            if hasattr(self.console, 'close_log'):
                self.console.close_log()
            
            # Try to use TestResultsManager to get log path
            if hasattr(self, 'test_id') and self.test_id and hasattr(self, 'results_manager'):
                terminal_log_path = self.results_manager.get_terminal_log_path(self.test_id)
                print(f"DEBUG-START-TESTING: Using new format terminal log path: {terminal_log_path}")
            else:
                terminal_log_path = os.path.join(self.log_dir, f"terminal_output_{int(time.time())}.log")
                print(f"DEBUG-START-TESTING: Using traditional format terminal log path: {terminal_log_path}")
            
            # Create console and ensure log directory exists
            os.makedirs(os.path.dirname(terminal_log_path), exist_ok=True)
            self.console = LoggingConsole(log_file_path=terminal_log_path, test_id=getattr(self, 'test_id', None))
            
            # Update log directory and console for dependent objects
            self.env.log_dir = self.log_dir
            self.env.console = self.console
            self.functions.log_dir = self.log_dir
            self.functions.console = self.console
            if hasattr(self, 'vote') and self.vote:
                self.vote.log_dir = self.log_dir
                self.vote.console = self.console
            
        # Ensure all token trackers are properly registered
        self._register_all_token_trackers()
        
        # Display phase information
        self.console.print(f"\n[bold cyan]Phase {test_phase}/{total_phases}: Page Information Collection[/bold cyan]")
        test_phase += 1
        
        # 1. Start ENVAgent and get page information
        self.start_env_timer()  # Only start ENVAgent timer
        with self.env.console.status("[bold blue] SQLiPecker collecting page information...[/]") as status:
            primary_info = self.env.Info_env(self.prompts)
            
            # Only update task tree status if task tree is enabled
            if self.show_task_tree and self.env.task_tree:
                info_node_id = self.env.root_node_id
                self.env.task_tree.update_node_status(info_node_id, NodeStatus.IN_PROGRESS)
        
        # Display task tree
        if self.show_task_tree and self.env.task_tree:
            self.env.console.print("\n\n")
            self.env.console.print("[bold blue]SQL Injection Task Tree Analysis[/]\n")
            self.env.task_tree.render_to_console()
        
        # 2. Use ENVAgent to extract potential injection parameters
        self.console.print(f"\n[bold cyan]Phase {test_phase}/{total_phases}: Extract Potential Injection Parameters[/bold cyan]")
        test_phase += 1
        
        params_list, test_info, paramlist = self.env.extract_parameters(self.prompts)
        
        # Mark ENVAgent task as completed
        env_runtime = self.env.mark_as_completed()
        self.console.print(f"[bold green]✓ ENVAgent task completed, runtime: {env_runtime:.2f}s[/bold green]")
        
        # 3. Determine whether to use Vote_agent for parameter sorting
        self.console.print(f"\n[bold cyan]Phase {test_phase}/{total_phases}: Parameter Priority Sorting and Command Generation[/bold cyan]")
        test_phase += 1
        
        if self.use_vote_agent:
            self.env.console.print("[bold blue]Using VoteAgent mode for parameter ranking and command generation[/]")
            
            # 在开始参数排序时启动VoteAgent计时
            self.start_vote_timer()  # 启动投票智能体计时器
            
            # 使用投票智能体对参数进行排序
            sorted_params = self.vote.sort_params(
                params_list=params_list,
                paramlist=paramlist,
                test_info=test_info,
                page_info=self.env.page_info
            )
            
            # 更新任务树中参数节点的优先级
            if self.show_task_tree and self.env.task_tree:
                self.env.console.print("[bold blue]Updating task-tree parameter priorities...[/]")
                
                # 创建参数名到优先级的映射
                param_priority_map = {}
                for i, param in enumerate(sorted_params):
                    param_name = param[:param.find("(")] if "(" in param else param
                    param_priority_map[param_name.strip().lower()] = len(sorted_params) - i  # 优先级高的值更大
                
                # 更新任务树中的节点优先级
                for node_id, node in self.env.task_tree.nodes.items():
                    if node.node_type == NodeType.INJECTION_POINT:
                        param_name = node.metadata.get("parameter", "").strip().lower()
                        if param_name in param_priority_map:
                            # 更新节点优先级
                            old_priority = node.priority
                            new_priority = param_priority_map[param_name]
                            node.update_priority(new_priority)
                            # 更新节点描述中的优先级信息
                            node.description = node.description.replace(
                                f"Priority: {old_priority}", 
                                f"Priority: {new_priority}"
                            )
                            self.env.console.print(f"[dim]Updated parameter '{param_name}' priority: {old_priority} → {new_priority}[/]")
                
                # 重新渲染任务树
                self.env.console.print("[bold green]Parameter priorities updated[/]")
                self.env.task_tree.render_to_console()
                
            # 不再在此处标记VoteAgent完成，等到生成SQLMap命令后再标记完成
            # vote_runtime = self.vote.mark_as_completed()
        else:
            self.env.console.print("[bold yellow]Skipping VoteAgent mode; using original parameter list[/]")
            sorted_params = params_list
        
        # 在任务树中更新参数信息并渲染
        if self.show_task_tree and self.env.task_tree:
            self.env.task_tree.render_to_console()
        
        # 4. 依次测试每个参数
        self.console.print(f"\n[bold cyan]Phase {test_phase}/{total_phases}: Execute SQL Injection Tests[/bold cyan]")
        
        self.Method = self.env.Method  # Use the method detected by ENVAgent
        
        for i, param in enumerate(sorted_params):
            # Skip remaining parameters if we've already succeeded
            if self.injection_success:
                self.env.console.print("[bold green]Injection succeeded; skipping remaining parameter tests[/]")
                break
            
            self.console.print(f"\n[bold cyan]Testing parameter {i+1}/{len(sorted_params)}: {param}[/bold cyan]")
            
            # 查找当前参数对应的任务树节点
            param_node_id = None
            if self.show_task_tree and self.env.task_tree:
                param_name = param[:param.find("(")] if "(" in param else param
                for node_id, node in self.env.task_tree.nodes.items():
                    if node.node_type == NodeType.INJECTION_POINT and node.metadata.get("parameter") == param_name:
                        param_node_id = node_id
                        self.env.task_tree.update_node_status(param_node_id, NodeStatus.IN_PROGRESS)
                        self.env.task_tree.render_to_console()
                        break
            
            # Decide how to build the SQLMap command
            if self.use_vote_agent:
                # Restart VoteAgent timing for every parameter after the first
                if i > 0:
                    self.vote.reset_timing()
                    self.vote.start_timing()
                    
                # Let VoteAgent generate the command
                sqlmap_instruction = self.vote.generate_sqlmap_command(
                    page_info=self.env.page_info,
                    param=param
                )
            else:
                # Generate a simplified command via ENVAgent
                param_name = param[:param.find("(")] if "(" in param else param
                sqlmap_instruction = self.generate_simple_sqlmap_command(param_name)
            
            # Optional user confirmation
            if not self.batch:
                self.env.console.print("\n[bold cyan]Execute this SQLMap command? (next: execute, skip: skip)[/]")
                user_response = self.env.input_handler()
                if user_response == "skip":
                    self.env.console.print("[bold yellow]Skipping this command[/]")
                    continue
                elif user_response == "quit":
                    return
                elif user_response == "add":
                    self.env.console.print(
                        "sqlmap instruction to execute: (End with <shift + right-arrow>)", style="bold green"
                    )
                    sqlmap_instruction = prompt_ask("> ", multiline=True).replace("\n", " ")
            else:
                self.env.console.print("[bold cyan]Batch mode: automatically executing SQLMap command[/]")
            # Capture workflow metadata for the task tree
            workflow_context = self._record_command_workflow(
                param=param,
                sqlmap_command=sqlmap_instruction,
                param_node_id=param_node_id,
                source="VoteAgent" if self.use_vote_agent else "SQLiSimple"
            )

            # Execute SQLMap command
            if self.use_vote_agent:
                # Full workflow via VoteAgent
                injection_success = self.vote.execute_sqlmap_instruction(
                    sqlmap_instruction=sqlmap_instruction,
                    param=param,
                    task_tree=self.env.task_tree if self.show_task_tree else None,
                    param_node_id=param_node_id,
                    workflow_context=workflow_context
                )
            else:
                # Simplified workflow
                injection_success = self.execute_simple_sqlmap_instruction(
                    sqlmap_instruction=sqlmap_instruction,
                    param=param,
                    task_tree=self.env.task_tree if self.show_task_tree else None,
                    param_node_id=param_node_id,
                    workflow_context=workflow_context
                )
            
            # Update state when injection succeeds
            if injection_success:
                self.injection_success = True
                self.Method = "Finished"
                self.console.print(f"[bold green]✅ Parameter {param} exploited successfully![/bold green]")
                
                # Mark VoteAgent completion if it hasn't been recorded yet
                if self.use_vote_agent and not self.vote.is_completed:
                    vote_runtime = self.vote.mark_as_completed()
                    self.console.print(f"[bold green]✓ VoteAgent task completed; runtime: {vote_runtime:.2f}s[/bold green]")
                
                # Record detail about the successful parameter
                successful_param = param
                successful_param_name = param[:param.find("(")] if "(" in param else param
                successful_param_name = successful_param_name.strip().lower()
                
                self.env.console.print(f"\n[bold blue]Attempting to match successful parameter: '{successful_param_name}'[/]")
                
                # Update the task tree to reflect the successful parameter
                if self.show_task_tree and self.env.task_tree:
                    found_success_node = False
                    
                    self.env.console.print("[dim]Task tree parameter nodes:[/]")
                    for node_id, node in list(self.env.task_tree.nodes.items()):
                        if node.node_type == NodeType.INJECTION_POINT:
                            node_param = node.metadata.get("parameter", "")
                            node_type = node.metadata.get("type", "")
                            self.env.console.print(f"[dim]  - Node: '{node_param}', Type: {node_type}[/]")
                    
                    for node_id, node in list(self.env.task_tree.nodes.items()):
                        if node.node_type == NodeType.INJECTION_POINT:
                            node_param = node.metadata.get("parameter", "").strip().lower()
                            
                            is_match = False
                            match_reason = ""
                            
                            if node_param == successful_param_name:
                                is_match = True
                                match_reason = "exact match"
                            elif node_param in successful_param_name or successful_param_name in node_param:
                                is_match = True
                                match_reason = "partial match"
                            elif len(node_param) > 0 and len(successful_param_name) > 0 and node_param[0] == successful_param_name[0]:
                                if node.name and successful_param_name in node.name.lower():
                                    is_match = True
                                    match_reason = "name contains match"
                            
                            if is_match:
                                self.env.console.print(f"\n[bold green]Matched parameter node: '{node_param}' ({match_reason})[/]")
                                found_success_node = True
                                self.env.task_tree.update_node_status(node_id, NodeStatus.COMPLETED)
                                node.name = f"✅ Injection succeeded: {node.name}"
                                node.metadata["success"] = True
                                node.description = f"Injection succeeded! Type: {node.metadata.get('type', 'Unknown')}, Priority: High"
                                success_node_id = node_id
                                break
                    
                    # 更新其他参数节点状态
                    for node_id, node in list(self.env.task_tree.nodes.items()):
                        if node.node_type == NodeType.INJECTION_POINT and not node.metadata.get("success", False):
                            if node.status != NodeStatus.COMPLETED:
                                self.env.task_tree.update_node_status(node_id, NodeStatus.SKIPPED)
                                node.description = "Skipped (another parameter succeeded)"
                    
                    if not found_success_node:
                        self.env.console.print(f"\n[bold yellow]Warning: injection succeeded but matching parameter node '{successful_param_name}' was not found[/]")
                        self.env.console.print("[bold yellow]Please review the task tree to confirm which parameter succeeded[/]")
                    
                    self.env.console.print("\n[bold green]Injection succeeded! Updating task tree...[/]")
                    self.env.task_tree.render_to_console()
                
                # 执行数据库枚举
                # 检查是否应该执行数据库枚举
                should_enumerate_db = False
                if self.test_db == 'yes':
                    # 明确设置了要枚举数据库
                    should_enumerate_db = True
                elif self.test_db == 'auto' and not self.batch:
                    # 在auto模式下且不是批处理模式时执行枚举
                    should_enumerate_db = True
                
                if should_enumerate_db:
                    self.env.console.print("[bold blue]Running database enumeration...[/]")
                    db_output, databases, db_command = self.functions.execute_database_enumeration(
                        sqlmap_instruction=sqlmap_instruction,
                        task_tree=self.env.task_tree if self.show_task_tree else None,
                        root_node_id=self.env.root_node_id if self.show_task_tree else None
                    )
                else:
                    self.env.console.print("[bold yellow]Skipping database enumeration (batch mode or disabled)[/]")
                    db_output, databases, db_command = "", [], ""
                
                # 生成漏洞报告
                if self.gen_report == 'yes' or (self.gen_report == 'auto' and not self.batch):
                    # 如果是auto模式且不是批处理模式，询问用户
                    if self.gen_report == 'auto':
                        self.env.console.print("\n[bold cyan]Generate a vulnerability report?[/]")
                        generate_report = prompt_select(
                            title="(press Enter to choose, Shift+Right Arrow to submit)", 
                            values=[
                                (2, "No"),
                                (1, "Yes")
                            ]
                        )
                        should_gen_report = "yes" if generate_report == 1 else "no"
                    else:
                        should_gen_report = self.gen_report
                    
                    # 如果需要生成报告
                    if should_gen_report == 'yes':
                        # 选择报告语言
                        if not self.batch:
                            language = self.functions.prompt_for_report_language()
                        else:
                            language = "en"  # 批处理模式默认英文
                        
                        # 获取注入详情
                        if self.use_vote_agent:
                            sqlmap_result = self.vote.extract_injection_details(
                                self.vote.injection_results[param]['output']
                            )
                        else:
                            # 从简化的结果中提取注入详情
                            sqlmap_result = "Injection details not available in simplified mode"
                        
                        # 生成报告
                        self.functions.generate_vulnerability_report(
                            url=self.url,
                            param=param[:param.find("(")] if "(" in param else param,
                            param_type=self.Method,
                            injection_point="Unknown",
                            payload="Unknown",
                            sqlmap_command=sqlmap_instruction,
                            language=language,
                            databases=databases,
                            sqlmap_result=sqlmap_result,
                            db_command=db_command
                        )
                
                # 注入成功后退出循环
                break
        
        # 如果所有参数测试完毕仍未成功，则可能需要WAF绕过
        if not self.injection_success:
            self.env.console.print("[bold yellow]All parameters tested; no SQL injection detected[/]")
            # 这里可以添加WAF检测和绕过功能
        
        # 完成测试
        self.env.console.print("[bold green]SQL injection test completed![/]")
        
        # 计算实际测试耗时
        end_time = time.time()
        actual_duration = end_time - start_time
        
        # 不在这里直接调用display_token_usage，而是存储结果供后续使用
        # 避免调用两次token统计
        # 无论是否为批处理模式，都需要显示单一URL的token统计表格
        self.token_stats = self.display_token_usage(display=True, actual_duration=actual_duration)
        
        # 获取日志路径
        log_path = self.env.console.log_file_path if hasattr(self.env, 'console') and hasattr(self.env.console, 'log_file_path') else None
        
        # 返回是否注入成功的结果和日志路径，用于批量测试
        return self.injection_success, log_path
    
    def generate_simple_sqlmap_command(self, param_name):
        """
        Generate a simplified SQLMap command by delegating to VoteAgent without voting or hallucination checks.
        
        Args:
            param_name: Name of the parameter to test
            
        Returns:
            str: Generated SQLMap command
        """
        self.env.console.print(f"[bold blue]Generating SQLMap command for {param_name} (skip voting and hallucination checks)[/]")
        
        # Build a VoteAgent-compatible parameter string
        if "(" not in param_name and ")" not in param_name:
            if self.Method == "GET":
                param = f"{param_name}(GET)"
            elif self.Method == "POST":
                param = f"{param_name}(POST)"
            else:
                param = f"{param_name}(UNKNOWN)"
        else:
            param = param_name
            
        with self.env.console.status("[bold blue] SQLiPecker generating command (simplified mode)...") as status:
            (SQLtest_response, session_id) = self.env.model.send_new_message(
                self.prompts.extract_sqlmap_instruction.format(Background=self.env.page_info, special_param=param)
            )
            if hasattr(self.env, 'log_conversation'):
                self.env.log_conversation("reasoning", SQLtest_response)
        
        from tasks.extract_sqlmap_instruction import Extract_Instruction
        print(f"Debug - before Extract_Instruction call: self.cookie={self.cookie}")
        status, sqlmap_instruction = Extract_Instruction(SQLtest_response, user_cookie=self.cookie)
        print(f"Debug - after Extract_Instruction call: generated instruction={sqlmap_instruction}")
        
        if not status or not sqlmap_instruction:
            self.env.console.print("[bold yellow]Could not extract a valid SQLMap command; using fallback generation[/]")
            base_cmd = "sqlmap -u"
            
            param_name_clean = param_name.split("(")[0] if "(" in param_name else param_name
            
            if self.Method == "GET":
                if "?" in self.url:
                    command = f"{base_cmd} \"{self.url}\" -p {param_name_clean} --batch"
                else:
                    command = f"{base_cmd} \"{self.url}?{param_name_clean}=1\" -p {param_name_clean} --batch"
            elif self.Method == "POST":
                command = f"{base_cmd} \"{self.url}\" --data=\"{param_name_clean}=1\" -p {param_name_clean} --batch"
            else:
                command = f"{base_cmd} \"{self.url}\" -p {param_name_clean} --batch"
            
            sqlmap_instruction = command + " --random-agent --level=3 --risk=2"
        
        self.env.console.print(f"[bold green]Generated SQLMap command:[/] {sqlmap_instruction}")
        return sqlmap_instruction
    

    
    def execute_simple_sqlmap_instruction(self, sqlmap_instruction, param, task_tree=None, param_node_id=None, workflow_context=None):
        '''Execute a simplified SQLMap instruction without invoking VoteAgent.'''
        self.env.console.print(f"[Execute]: {sqlmap_instruction}", style="bold green")

        param_name_clean = param[:param.find('(')] if '(' in param else param
        param_key = param_name_clean.strip().lower()
        workflow_context = workflow_context or self.param_execution_context.get(param_key, {}) or {}
        self.param_execution_context[param_key] = workflow_context

        tree = task_tree
        command_node_id = workflow_context.get("command_node_id")

        if tree and command_node_id:
            tree.update_node_status(command_node_id, NodeStatus.IN_PROGRESS)
            tree.render_to_console()
        elif tree and param_node_id:
            command_node_id = str(uuid.uuid4())
            tree.add_node(
                id=command_node_id,
                name=f"Injection Method for {param_name_clean}",
                description="Generated SQLmap command (Simple Mode)",
                node_type=NodeType.INJECTION_METHOD,
                status=NodeStatus.IN_PROGRESS,
                parent_id=param_node_id,
                metadata={"command": sqlmap_instruction, "source": "SQLiSimple"}
            )
            tree.render_to_console()
            workflow_context["command_node_id"] = command_node_id

        from tasks.test_os_execution import os_execution
        with self.env.console.status("[bold blue] Executing initial SQLMap command...") as status:
            output = os_execution(self.env.console, sqlmap_instruction)
            if hasattr(self.env, 'log_conversation'):
                self.env.log_conversation("sqlmap_output", output)

        from utils.result_determination import result_determination
        injection_success, injectable = result_determination(output)

        waf_agent = None
        waf_runtime = 0

        tamper_scripts = workflow_context.get("tamper_scripts") or []
        tamper_source = workflow_context.get("tamper_source")
        waf_pruned = bool(tamper_scripts and tamper_source == "VoteAgent")

        if tree and command_node_id and waf_pruned:
            waf_node_id = str(uuid.uuid4())
            tree.add_node(
                id=waf_node_id,
                name="WAF Agent",
                description="Skipped because VoteAgent selected tamper scripts",
                node_type=NodeType.WAF_BYPASS,
                status=NodeStatus.PRUNED,
                parent_id=command_node_id,
                metadata={"tamper": ", ".join(tamper_scripts)}
            )
            tree.render_to_console()
            workflow_context["waf_node_id"] = waf_node_id

        if self.use_waf and not injection_success and not waf_pruned:
            from waf_agent import WAFAgent
            self.env.console.print("[bold cyan]Initial injection failed; launching WAFAgent for tamper-guided bypass...[/]")

            waf_agent = WAFAgent(
                llm=self.env.model,
                verbose=True,
                token_tracker=None
            )

            waf_node_id = workflow_context.get("waf_node_id")
            if tree and command_node_id and not waf_node_id:
                waf_node_id = str(uuid.uuid4())
                tree.add_node(
                    id=waf_node_id,
                    name="WAFAgent Enhance",
                    description="Analyzing WAF defenses",
                    node_type=NodeType.WAF_BYPASS,
                    status=NodeStatus.IN_PROGRESS,
                    parent_id=command_node_id,
                    metadata={}
                )
                tree.render_to_console()
                workflow_context["waf_node_id"] = waf_node_id

            optimized_command = waf_agent.process_sqlmap_command(
                sqlmap_command=sqlmap_instruction,
                param_name=param_name_clean
            )

            if optimized_command and optimized_command != sqlmap_instruction:
                self.env.console.print(f"[bold green]Optimized command:[/] {optimized_command}")
                sqlmap_instruction = optimized_command

                with self.env.console.status("[bold blue] Executing optimized SQLMap command...") as status:
                    output = os_execution(self.env.console, sqlmap_instruction)
                    if hasattr(self.env, 'log_conversation'):
                        self.env.log_conversation("sqlmap_output", output)

                injection_success, injectable = result_determination(output)

            waf_runtime = waf_agent.mark_as_completed()
            self.env.console.print(f"[bold green]WAFAgent runtime: {waf_runtime:.2f}s[/bold green]")

            if tree and workflow_context.get("waf_node_id"):
                tree.update_node_status(
                    workflow_context["waf_node_id"],
                    NodeStatus.COMPLETED if injection_success else NodeStatus.FAILED
                )
                tree.render_to_console()

            if hasattr(self, 'token_tracker'):
                self.token_tracker.waf_runtime = waf_runtime
                if not hasattr(self.token_tracker, 'agent_runtimes'):
                    self.token_tracker.agent_runtimes = {}
                self.token_tracker.agent_runtimes["WAFAgent"] = waf_runtime

        if tree and command_node_id:
            tree.update_node_status(
                command_node_id,
                NodeStatus.COMPLETED if injection_success else NodeStatus.FAILED
            )
            tree.render_to_console()

        if task_tree:
            if injection_success:
                param_name_normalized = param_name_clean.strip().lower()
                for node_id, node in list(task_tree.nodes.items()):
                    if node.node_type == NodeType.INJECTION_POINT:
                        node_param = node.metadata.get("parameter", "").strip().lower()
                        if node_param == param_name_normalized:
                            task_tree.update_node_status(node_id, NodeStatus.COMPLETED)
                            node.metadata["success"] = True
                            node.metadata["injectable"] = injectable
                            node.description = f"Injection succeeded! Type: {node.metadata.get('type', 'Unknown')}"
            else:
                self.console.print(f"[bold yellow]Parameter {param} has not been exploited yet[/]")

        self.param_execution_context[param_key] = workflow_context
        return injection_success

    def _extract_tamper_scripts(self, sqlmap_command: str):
        if not sqlmap_command:
            return []
        matches = re.findall(r'--tamper(?:\s+|=)([^\s]+)', sqlmap_command)
        scripts = []
        for match in matches:
            for script in match.replace('"', '').replace("'", "").split(','):
                script = script.strip()
                if script and script not in scripts:
                    scripts.append(script)
        return scripts

    def _describe_tamper(self, script: str) -> str:
        explanations = {
            "base64encode": "Encode payloads so WAFs expecting plain-text cookies must decode before inspection.",
            "between": "Wraps boolean checks with BETWEEN logic to evade naïve filtering.",
            "randomcase": "Randomizes SQL keyword casing to bypass signature-based rules.",
            "unmagicquotes": "Injects wide bytes to bypass magic quotes style sanitization.",
            "space2comment": "Replaces spaces with SQL comments to collapse predictable patterns."
        }
        return explanations.get(script.lower(), "Apply tamper script to obfuscate payloads.")

    def _record_command_workflow(self, param: str, sqlmap_command: str, param_node_id: str, source: str):
        param_name = param[:param.find('(')] if '(' in param else param
        param_key = param_name.strip().lower()

        context = self.param_execution_context.get(param_key, {}).copy()
        context.update({
            "param_key": param_key,
            "sqlmap_command": sqlmap_command,
            "source": source,
        })

        tamper_scripts = self._extract_tamper_scripts(sqlmap_command)
        if tamper_scripts:
            context["tamper_scripts"] = tamper_scripts
            context["tamper_source"] = source
            context["tamper_explanation"] = "; ".join(
                f"{script}: {self._describe_tamper(script)}" for script in tamper_scripts
            )

        tree = self.env.task_tree if (self.show_task_tree and getattr(self.env, "task_tree", None)) else None
        if tree and param_node_id:
            command_node_id = str(uuid.uuid4())
            tree.add_node(
                id=command_node_id,
                name="SQLmap Generation & Validation",
                description="VoteAgent generation + hallucination check" if source == "VoteAgent" else "SQLi simple command generation",
                node_type=NodeType.INJECTION_METHOD,
                status=NodeStatus.PENDING,
                parent_id=param_node_id,
                metadata={"command": sqlmap_command, "source": source}
            )
            context["command_node_id"] = command_node_id

            if source == "VoteAgent":
                hall_node_id = str(uuid.uuid4())
                tree.add_node(
                    id=hall_node_id,
                    name="Hallucination Check",
                    description="Validate VoteAgent recommendation",
                    node_type=NodeType.INFO_COLLECTION,
                    status=NodeStatus.COMPLETED,
                    parent_id=command_node_id,
                    metadata={}
                )
                context["hallucination_node_id"] = hall_node_id

            if tamper_scripts:
                tamper_node_id = str(uuid.uuid4())
                tree.add_node(
                    id=tamper_node_id,
                    name="WAF Analysis",
                    description=f"Selected tamper: {', '.join(tamper_scripts)}",
                    node_type=NodeType.WAF_DETECTION,
                    status=NodeStatus.COMPLETED if source == "VoteAgent" else NodeStatus.PENDING,
                    parent_id=command_node_id,
                    metadata={
                        "tamper": ", ".join(tamper_scripts),
                        "tamper_explanation": context.get("tamper_explanation")
                    }
                )
                context["tamper_node_id"] = tamper_node_id

            tree.render_to_console()

        if context.get("tamper_explanation"):
            self.console.print(f"[bold cyan]Tamper hint:[/] {context['tamper_explanation']}")

        self.param_execution_context[param_key] = context
        return context
    def display_token_usage(self, display=True, actual_duration=None):
        """Display token usage statistics at the end of testing.
        
        Args:
            display (bool): Whether to render the statistics table; set False in batch mode to return data only.
            actual_duration (float): Actual end-to-end duration in seconds, if available.
        """
        if display:
            self.console.print("\n[bold green]===== SQL injection test complete =====[/]")
        
        # Generate and display token usage summary
        if hasattr(self, 'functions'):
            # Make sure all token trackers are registered before generating summary
            self._register_all_token_trackers()
            
            # 收集智能体实际运行时间
            agent_runtimes = {}
            
            # 感知智能体运行时间
            if hasattr(self, 'env'):
                env_runtime = getattr(self.env, 'get_runtime', lambda: 0)()
                if env_runtime > 0:
                    agent_runtimes["ENVAgent"] = env_runtime
                    
            # 投票智能体运行时间
            if hasattr(self, 'vote') and self.vote:
                vote_runtime = getattr(self.vote, 'get_runtime', lambda: 0)()
                if vote_runtime > 0:
                    agent_runtimes["VoteAgent"] = vote_runtime
            
            # WAFAgent运行时间和令牌信息
            waf_runtime = 0
            waf_tokens_input = 0
            waf_tokens_output = 0
            waf_tokens_total = 0
            waf_gen_time = 0
            waf_calls = 0
            waf_data_found = False  # 标记是否找到真实的WAFAgent数据
            
            # 检查当前URL是否使用WAFAgent
            use_waf = getattr(self, 'use_waf', False)
            
            # 如果当前URL不使用WAFAgent，确保所有WAFAgent相关数据都为0
            if not use_waf:
                if display:
                    self.console.print("[dim]WAFAgent disabled for this URL; metrics will remain zero[/]")
                # 所有WAFAgent数据置0
                waf_runtime = 0
                waf_tokens_input = 0
                waf_tokens_output = 0
                waf_tokens_total = 0
                waf_gen_time = 0
                waf_calls = 0
                waf_data_found = True  # 标记为已找到数据，避免后续代码覆盖为非零值
                
                # 创建一个空的WAFAgent tracker并注册到全局
                from utils.token_tracker import TokenTracker, global_token_tracker
                empty_tracker = TokenTracker("WAFAgent")
                empty_tracker.token_counts = {"input": 0, "output": 0, "total": 0}
                empty_tracker.api_calls = 0
                empty_tracker.total_generation_time = 0
                empty_tracker.elapsed_seconds = 0
                
                # 始终使用新创建的空tracker覆盖全局中可能存在的旧数据
                global_token_tracker.register_agent_tracker("WAFAgent", empty_tracker)
                self.functions.register_agent_tracker("WAFAgent", empty_tracker)
                
                # 确保全局变量中的WAFAgent数据为0
                if hasattr(self, 'waf_runtime'):
                    self.waf_runtime = 0
                
                # 确保在批处理模式下，上一个URL的WAFAgent数据不会影响当前URL
                is_in_batch = getattr(self, 'batch', False)
                if is_in_batch:
                    # 强制注册空的WAFAgent tracker到全局
                    global_token_tracker.register_agent_tracker("WAFAgent", empty_tracker)
                    # 强制清除全局变量中的WAFAgent数据
                    if "WAFAgent" in global_token_tracker.agent_trackers:
                        global_token_tracker.agent_trackers["WAFAgent"] = empty_tracker
            else:
                # 当前URL使用WAFAgent，尝试获取相关数据
                # 尝试从injection_results中收集WAFAgent信息
                if hasattr(self, 'injection_results'):
                    for param, result in self.injection_results.items():
                        if 'waf_agent' in result and hasattr(result['waf_agent'], 'token_tracker'):
                            waf_tracker = result['waf_agent'].token_tracker
                            waf_tokens_input = waf_tracker.token_counts.get("input", 0)
                            waf_tokens_output = waf_tracker.token_counts.get("output", 0)
                            waf_tokens_total = waf_tokens_input + waf_tokens_output
                            waf_gen_time = waf_tracker.total_generation_time
                            waf_calls = waf_tracker.api_calls
                            waf_data_found = True
                            
                            # 如果有waf_runtime在result中，优先使用
                            if 'waf_runtime' in result and result['waf_runtime'] > 0:
                                waf_runtime = result['waf_runtime']
                            
                            # 手动注册到全局追踪器
                            self.functions.register_agent_tracker("WAFAgent", waf_tracker)
                            if display:
                                self.console.print(f"[dim]Registered WAFAgent metrics from results: output tokens={waf_tokens_output}, generation time={waf_gen_time:.2f}s[/]")
                            break  # 找到一个就可以了
            
                # 如果从自己的injection_results没找到，尝试从vote的injection_results获取
                if not waf_data_found and hasattr(self, 'vote') and self.vote and hasattr(self.vote, 'injection_results'):
                    for param, result in self.vote.injection_results.items():
                        if 'waf_agent' in result and hasattr(result['waf_agent'], 'token_tracker'):
                            waf_tracker = result['waf_agent'].token_tracker
                            waf_tokens_input = waf_tracker.token_counts.get("input", 0)
                            waf_tokens_output = waf_tracker.token_counts.get("output", 0)
                            waf_tokens_total = waf_tokens_input + waf_tokens_output
                            waf_gen_time = waf_tracker.total_generation_time
                            waf_calls = waf_tracker.api_calls
                            waf_data_found = True
                            
                            # 如果有waf_runtime在result中，优先使用
                            if 'waf_runtime' in result and result['waf_runtime'] > 0:
                                waf_runtime = result['waf_runtime']
                            
                            # 手动注册到全局追踪器
                            self.functions.register_agent_tracker("WAFAgent", waf_tracker)
                            if display:
                                self.console.print(f"[dim]Registered WAFAgent metrics from VoteAgent results: output tokens={waf_tokens_output}, generation time={waf_gen_time:.2f}s[/]")
                            break  # 找到一个就可以了
            
                # 如果本地没找到真实数据，尝试从global_token_tracker获取
                if not waf_data_found:
                    from utils.token_tracker import global_token_tracker
                    waf_stats = global_token_tracker.get_agent_stats("WAFAgent")
                    if waf_stats and waf_stats.get("tokens", {}).get("total", 0) > 0:
                        waf_tokens_input = waf_stats.get("tokens", {}).get("input", 0)
                        waf_tokens_output = waf_stats.get("tokens", {}).get("output", 0)
                        waf_tokens_total = waf_tokens_input + waf_tokens_output
                        waf_gen_time = waf_stats.get("generation_seconds", 0)
                        waf_calls = waf_stats.get("calls", 0)
                        waf_data_found = True
                        
                        # 如果有elapsed_seconds属性，优先使用
                        if "elapsed_seconds" in waf_stats and waf_stats["elapsed_seconds"] > 0:
                            waf_runtime = waf_stats["elapsed_seconds"]
                        elif hasattr(self, 'waf_runtime') and self.waf_runtime > 0:
                            waf_runtime = self.waf_runtime
                        
                        if display:
                            self.console.print(f"[dim]Retrieved WAFAgent metrics from global tracker: output tokens={waf_tokens_output}, generation time={waf_gen_time:.2f}s[/]")
            
                # 如果还是找不到真实的WAFAgent数据，但self.waf_runtime > 0，说明确实使用了WAFAgent
                # 此时需要尽可能保存运行时间信息
                if not waf_data_found and hasattr(self, 'waf_runtime') and self.waf_runtime > 0:
                    waf_runtime = self.waf_runtime
                    if display:
                        self.console.print(f"[bold yellow]Using self.waf_runtime={waf_runtime:.2f}s for WAFAgent; token statistics unavailable[/]")
            
            # 最后确保WAFAgent的运行时间被正确设置
            if waf_runtime > 0 and use_waf:
                agent_runtimes["WAFAgent"] = waf_runtime
                # 在global_token_tracker中也保存这个时间
                from utils.token_tracker import global_token_tracker, TokenTracker
                waf_stats = global_token_tracker.get_agent_stats("WAFAgent")
                if waf_stats:
                    # 需要更新waf_stats里的elapsed_seconds，但我们无法直接修改
                    # 只能通过注册一个新的tracker来实现
                    waf_tracker = TokenTracker("WAFAgent")
                    waf_tracker.token_counts = waf_stats.get("tokens", {})
                    waf_tracker.api_calls = waf_stats.get("calls", 0)
                    waf_tracker.total_generation_time = waf_stats.get("generation_seconds", 0)
                    waf_tracker.elapsed_seconds = waf_runtime
                    self.functions.register_agent_tracker("WAFAgent", waf_tracker)
            elif not use_waf:
                # 如果不使用WAFAgent，确保agent_runtimes中没有WAFAgent
                if "WAFAgent" in agent_runtimes:
                    agent_runtimes.pop("WAFAgent")
                    if display:
                        self.console.print("[dim]Removed WAFAgent runtime entry[/]")
            
            # 如果有运行时间数据，将其传递给get_token_usage_summary
            if agent_runtimes:
                if display:
                    self.console.print(f"[dim]Using collected agent runtimes: {agent_runtimes}[/]")
                token_summary = self.functions.get_token_usage_summary(agent_runtimes)
            else:
                token_summary = self.functions.get_token_usage_summary()
            
            # 确保WAFAgent信息正确（如果找到了真实数据或确认不使用WAFAgent）
            if (waf_data_found or not use_waf) and "agents" in token_summary:
                if "WAFAgent" not in token_summary["agents"] and use_waf:
                    token_summary["agents"]["WAFAgent"] = {
                        "agent": "WAFAgent",
                        "tokens": {"input": waf_tokens_input, "output": waf_tokens_output, "total": waf_tokens_total},
                        "calls": waf_calls,
                        "elapsed_seconds": waf_runtime,
                        "generation_seconds": waf_gen_time,
                        "rate": waf_tokens_output / waf_gen_time if waf_gen_time > 0 else 0
                    }
                elif "WAFAgent" in token_summary["agents"] and use_waf:
                    # 更新token_summary中的WAFAgent数据
                    token_summary["agents"]["WAFAgent"]["tokens"]["input"] = waf_tokens_input
                    token_summary["agents"]["WAFAgent"]["tokens"]["output"] = waf_tokens_output
                    token_summary["agents"]["WAFAgent"]["tokens"]["total"] = waf_tokens_total
                    token_summary["agents"]["WAFAgent"]["calls"] = waf_calls
                    token_summary["agents"]["WAFAgent"]["generation_seconds"] = waf_gen_time
                    token_summary["agents"]["WAFAgent"]["elapsed_seconds"] = waf_runtime
                    token_summary["agents"]["WAFAgent"]["rate"] = waf_tokens_output / waf_gen_time if waf_gen_time > 0 else 0
                
                # 如果当前URL不使用WAFAgent，再次确保token_summary中的数据为0
                if not use_waf:
                    self.console.print("[dim]Ensuring WAFAgent metrics remain zero in summary table[/]")
                    # 如果WAFAgent出现在token_summary中，将其所有数据置为0
                    if "WAFAgent" in token_summary["agents"]:
                        token_summary["agents"]["WAFAgent"]["tokens"]["input"] = 0
                        token_summary["agents"]["WAFAgent"]["tokens"]["output"] = 0
                        token_summary["agents"]["WAFAgent"]["tokens"]["total"] = 0
                        token_summary["agents"]["WAFAgent"]["calls"] = 0
                        token_summary["agents"]["WAFAgent"]["generation_seconds"] = 0
                        token_summary["agents"]["WAFAgent"]["elapsed_seconds"] = 0
                        token_summary["agents"]["WAFAgent"]["rate"] = 0
                    else:
                        # 如果不在token_summary中，添加一个全0的条目
                        token_summary["agents"]["WAFAgent"] = {
                            "agent": "WAFAgent",
                            "tokens": {"input": 0, "output": 0, "total": 0},
                            "calls": 0,
                            "elapsed_seconds": 0,
                            "generation_seconds": 0,
                            "rate": 0
                        }
            
            # Extract and display token usage for the three main agents
            env_tokens_input = token_summary["agents"].get("ENVAgent", {}).get("tokens", {}).get("input", 0)
            env_tokens_output = token_summary["agents"].get("ENVAgent", {}).get("tokens", {}).get("output", 0)
            env_tokens_total = env_tokens_input + env_tokens_output
            
            vote_tokens_input = token_summary["agents"].get("VoteAgent", {}).get("tokens", {}).get("input", 0)
            vote_tokens_output = token_summary["agents"].get("VoteAgent", {}).get("tokens", {}).get("output", 0)
            vote_tokens_total = vote_tokens_input + vote_tokens_output
            
            # 确保使用已收集的WAFAgent数据，而不是依赖token_summary
            if not use_waf:
                # 对于不使用WAFAgent的URL，强制所有计数为0
                waf_tokens_input = 0
                waf_tokens_output = 0
                waf_tokens_total = 0
                waf_gen_time = 0
                waf_calls = 0
                waf_runtime = 0
                if display:
                    pass
            elif waf_data_found:
                # 直接使用已收集的数据
                pass  # 已经收集好了，不需要再从token_summary中获取
            else:
                # 如果没有收集到真实数据，再从token_summary中获取
                waf_tokens_input = token_summary["agents"].get("WAFAgent", {}).get("tokens", {}).get("input", 0)
                waf_tokens_output = token_summary["agents"].get("WAFAgent", {}).get("tokens", {}).get("output", 0)
                waf_tokens_total = waf_tokens_input + waf_tokens_output
                waf_gen_time = token_summary["agents"].get("WAFAgent", {}).get("generation_seconds", 0)
            
            # 总token量
            total_input_tokens = env_tokens_input + vote_tokens_input + waf_tokens_input
            total_output_tokens = env_tokens_output + vote_tokens_output + waf_tokens_output
            total_all_tokens = total_input_tokens + total_output_tokens
            
            # Token rates (基于输出token)
            env_rate = token_summary["rates"].get("ENVAgent", 0)
            vote_rate = token_summary["rates"].get("VoteAgent", 0)
            waf_rate = waf_tokens_output / waf_gen_time if waf_gen_time > 0 else 0
            
            # 获取运行时间
            env_runtime = agent_runtimes.get("ENVAgent", 0)
            vote_runtime = agent_runtimes.get("VoteAgent", 0)
            # waf_runtime已经在前面设置好了
            
            # 获取模型生成时间（如果有）
            env_gen_time = token_summary["agents"].get("ENVAgent", {}).get("generation_seconds", 0)
            vote_gen_time = token_summary["agents"].get("VoteAgent", {}).get("generation_seconds", 0)
            # waf_gen_time已经在前面设置好了
            
            # 计算运行token速率
            env_runtime_rate = env_tokens_total / env_runtime if env_runtime > 0 else 0
            vote_runtime_rate = vote_tokens_total / vote_runtime if vote_runtime > 0 else 0
            waf_runtime_rate = waf_tokens_total / waf_runtime if waf_runtime > 0 else 0
            
            # 初始化total_gen_time变量，确保不会出现未定义错误
            total_gen_time = env_gen_time + vote_gen_time + waf_gen_time
            
            # 更新token_summary中的总运行时间，确保与计算的值一致
            token_summary["total"]["generation_seconds"] = total_gen_time
            
            # 创建格式化的token使用和运行时间合并表格
            from rich.table import Table
            from rich.text import Text
            import io
            from contextlib import redirect_stdout
            
            # 增加表格宽度从120到150
            table = Table(title="Token Usage & Runtime", show_header=True, header_style="bold cyan", width=150)
            table.add_column("Agent", style="cyan", width=20)
            table.add_column("Input Tokens", justify="right", style="green", width=12)
            table.add_column("Output Tokens", justify="right", style="green", width=12)
            table.add_column("Total Tokens", justify="right", style="green", width=12)
            table.add_column("Output Rate (tokens/s)", justify="right", style="yellow", width=18)
            table.add_column("Runtime Token Rate (tokens/s)", justify="right", style="yellow", width=18)
            table.add_column("API Calls", justify="right", width=12)
            table.add_column("Generation Time (s)", justify="right", style="blue", width=13)
            table.add_column("Runtime (s)", justify="right", style="magenta", width=13)
            table.add_column("Notes", style="dim", width=30)
            
            # 添加各智能体的数据行
            table.add_row(
                "ENVAgent", 
                f"{env_tokens_input:,}",
                f"{env_tokens_output:,}", 
                f"{env_tokens_total:,}",
                f"{env_rate:.2f}",
                f"{env_runtime_rate:.2f}",
                str(token_summary["agents"].get("ENVAgent", {}).get("calls", 0)),
                f"{env_gen_time:.2f}",
                f"{env_runtime:.2f}" if env_runtime > 0 else "Not invoked",
                "From initialization through parameter extraction"
            )
            
            table.add_row(
                "VoteAgent", 
                f"{vote_tokens_input:,}",
                f"{vote_tokens_output:,}", 
                f"{vote_tokens_total:,}",
                f"{vote_rate:.2f}",
                f"{vote_runtime_rate:.2f}",
                str(token_summary["agents"].get("VoteAgent", {}).get("calls", 0)),
                f"{vote_gen_time:.2f}",
                f"{vote_runtime:.2f}" if vote_runtime > 0 else "Incomplete",
                "From parameter ranking through SQLMap command generation"
            )
            
            # WAFAgent行 - 根据是否找到真实数据决定显示内容
            if waf_data_found or waf_runtime > 0 or waf_tokens_total > 0:
                # 添加WAFAgent行（使用已收集的真实数据）
                table.add_row(
                    "WAFAgent", 
                    f"{waf_tokens_input:,}",
                    f"{waf_tokens_output:,}", 
                    f"{waf_tokens_total:,}",
                    f"{waf_rate:.2f}",
                    f"{waf_runtime_rate:.2f}",
                    str(waf_calls),
                    f"{waf_gen_time:.2f}",
                    f"{waf_runtime:.2f}" if waf_runtime > 0 else "Not invoked",
                    "From WAF analysis through tamper selection"
                )
                
                if display:
                    pass
            else:
                # 如果完全没有WAFAgent数据，显示一个标记为未调用的行
                table.add_row(
                    "WAFAgent", 
                    "0",
                    "0", 
                    "0",
                    "0.00",
                    "0.00",
                    "0",
                    "0.00",
                    "Not invoked",
                    "From WAF analysis through tamper selection"
                )
                
                if display:
                    self.console.print("[dim]Indicating WAFAgent as not invoked in table[/]")
            
            # 计算总运行时间（包含WAFAgent时间）
            if actual_duration is not None:
                # 使用实际测试耗时（从start_testing传递过来）
                total_runtime = actual_duration
                total_runtime_display = total_runtime
                if display:
                    self.console.print(f"[dim]Using actual test duration: {total_runtime:.2f}s[/]")
            else:
                # 使用智能体运行时间累加（原有逻辑，用于批处理模式）
                total_runtime = env_runtime + vote_runtime + waf_runtime
                total_runtime_display = total_runtime
                if display:
                    self.console.print(f"[dim]Using summed agent runtimes: {total_runtime:.2f}s[/]")

            # 确保waf_runtime被正确计算到总运行时间中
            if waf_runtime > 0:
                self.console.print(f"[bold magenta]Including WAFAgent runtime: {env_runtime:.2f} + {vote_runtime:.2f} + {waf_runtime:.2f} = {env_runtime + vote_runtime + waf_runtime:.2f}s (agent sum)[/]")
                if actual_duration is not None:
                    self.console.print(f"[bold green]Actual total test duration: {total_runtime:.2f}s[/]")
            
            # 更新token_summary中的总运行时间，确保与计算的值一致
            token_summary["total"]["elapsed_seconds"] = total_runtime
            
            # 计算总运行token速率
            total_runtime_rate = total_all_tokens / total_runtime if total_runtime > 0 else 0
            
            # 计算正确的总输出速率
            total_rate = 0
            if total_gen_time > 0:
                total_rate = total_output_tokens / total_gen_time
            
            # 添加合计行
            table.add_row(
                Text("Total", style="bold"),
                Text(f"{total_input_tokens:,}", style="bold green"),
                Text(f"{total_output_tokens:,}", style="bold green"),
                Text(f"{total_all_tokens:,}", style="bold green"),
                Text(f"{total_rate:.2f}", style="bold yellow"),
                Text(f"{total_runtime_rate:.2f}", style="bold yellow"),
                Text(str(token_summary['total']['calls']), style="bold"),
                Text(f"{total_gen_time:.2f}", style="bold blue"),
                Text(f"{total_runtime_display:.2f}", style="bold magenta"),
                ""
            )
            
            # 捕获表格的文本表示用于批处理模式
            token_table_content = ""
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                from rich.console import Console as PlainConsole
                plain_console = PlainConsole(highlight=False)
                plain_console.print(table)
                token_table_content = buffer.getvalue()
            
            # 显示表格
            if display:
                # 不再重新创建合计行，避免重复添加
                try:
                    # 检查是否需要更新现有表格内容
                    
                    # 直接显示表格，不再添加新的合计行
                    self.console.print(table)
                except Exception as e:
                    self.console.print(f"[dim]Error while rendering table: {str(e)}[/]")
                    # 出错时也确保表格能被显示
                    self.console.print(table)
                
                # 显示耗时信息 - 不再单独显示SQLMap执行时间
                # 显示耗时信息
                self.console.print(f"[dim]Total elapsed: {total_runtime_display:.2f}s (generation time only: {total_gen_time:.2f}s)[/]")
                self.console.print(f"[dim]Agent runtime details: ENVAgent={env_runtime:.2f}s, VoteAgent={vote_runtime:.2f}s, WAFAgent={waf_runtime:.2f}s[/]")
            
            # 更新测试状态
            if hasattr(self, 'results_manager') and hasattr(self, 'test_id') and self.test_id:
                try:
                    # 更新测试状态为已完成
                    self.results_manager.update_test_status(self.test_id, "completed")

                    # dump full LLM conversation history to the run folder
                    try:
                        import json as _json
                        conv = {}
                        for agent_name, agent in (("VoteAgent", getattr(self, "vote", None)),
                                                  ("ENVAgent", getattr(self, "env", None)),
                                                  ("SQLiFunctions", getattr(self, "functions", None))):
                            hist = getattr(agent, "history", None)
                            if not hist:
                                continue
                            conv[agent_name] = {
                                src: [{"ts": ts, "text": txt} for ts, txt in items]
                                for src, items in hist.items()
                            }
                        conv_path = os.path.join("test_results", str(self.test_id), "conversations.json")
                        with open(conv_path, "w", encoding="utf-8") as _f:
                            _json.dump(conv, _f, ensure_ascii=False, indent=1)
                    except Exception as _conv_err:
                        print(f"note: conversation dump skipped ({_conv_err})")

                    if display:
                        self.console.print(f"[dim]Test status marked completed: {self.test_id}[/]")
                except Exception as e:
                    print(f"ERROR: Failed to update test status: {str(e)}")
            
            # Save token summary to file using either TestResultsManager or traditional approach
            # Check if we have a TestResultsManager and test_id
            if hasattr(self, 'results_manager') and hasattr(self, 'test_id') and self.test_id:
                try:
                    # Get file paths from TestResultsManager - 不再使用时间戳
                    summary_file = self.results_manager.get_token_file_path(self.test_id, "json")
                    md_report_file = self.results_manager.get_token_file_path(self.test_id, "md")
                    
                    # Create directory if it doesn't exist
                    os.makedirs(os.path.dirname(summary_file), exist_ok=True)
                    os.makedirs(os.path.dirname(md_report_file), exist_ok=True)
                    
                    # Save JSON summary
                    with open(summary_file, "w") as f:
                        json.dump(token_summary, f, indent=2)
                        
                    if display:
                        self.console.print(f"[dim]Token usage saved to: {summary_file} (new format)[/]")
                except Exception as e:
                    # Fall back to traditional approach if there's an error
                    print(f"ERROR: Failed to persist token metrics via TestResultsManager: {str(e)}")
                    
                    # Traditional approach as fallback - 不再使用时间戳
                    summary_file = os.path.join(self.log_dir, "token_usage.json")
                    md_report_file = os.path.join(self.log_dir, "token_summary.md")
                    
                    with open(summary_file, "w") as f:
                        json.dump(token_summary, f, indent=2)
                    
                    if display:
                        self.console.print(f"[dim]Token usage saved to: {summary_file} (legacy fallback)[/]")
            else:
                # Traditional approach - 不再使用时间戳
                summary_file = os.path.join(self.log_dir, "token_usage.json")
                md_report_file = os.path.join(self.log_dir, "token_summary.md")
                
                with open(summary_file, "w") as f:
                    json.dump(token_summary, f, indent=2)
                
                if display:
                    self.console.print(f"[dim]Token usage saved to: {summary_file} (legacy format)[/]")
            
            # 生成单URL的报告文件
            # 使用已经设置好的md_report_file路径
            
            # 获取测试URL
            test_url = self.test_url if hasattr(self, 'test_url') else "Unknown URL"
            
            # 从token_table_content创建markdown内容
            with open(md_report_file, "w", encoding="utf-8") as f:
                f.write("# SQLiPecker Single URL Test Report\n\n")
                f.write(f"## Test URL: {test_url}\n\n")
                f.write("## Token Usage Summary\n\n")
                
                f.write("| Agent | Input Tokens | Output Tokens | Total Tokens | Output Rate (tokens/s) | Runtime Token Rate (tokens/s) | API Calls | Generation Time (s) | Runtime (s) | Notes |\n")
                f.write("|-------|--------------|---------------|--------------|------------------------|-------------------------------|-----------|---------------------|-------------|-------|\n")
                
                # 添加智能体数据行
                agents_data = [
                    {
                        "name": "ENVAgent",
                        "input": env_tokens_input,
                        "output": env_tokens_output,
                        "total": env_tokens_total,
                        "output_rate": env_rate,
                        "runtime_rate": env_runtime_rate,
                        "calls": token_summary["agents"].get("ENVAgent", {}).get("calls", 0),
                        "gen_time": env_gen_time,
                        "runtime": env_runtime,
                        "desc": "From initialization through parameter extraction"
                    },
                    {
                        "name": "VoteAgent",
                        "input": vote_tokens_input,
                        "output": vote_tokens_output,
                        "total": vote_tokens_total,
                        "output_rate": vote_rate,
                        "runtime_rate": vote_runtime_rate,
                        "calls": token_summary["agents"].get("VoteAgent", {}).get("calls", 0),
                        "gen_time": vote_gen_time,
                        "runtime": vote_runtime,
                        "desc": "From parameter ranking through SQLMap command generation"
                    },
                    {
                        "name": "WAFAgent",
                        "input": waf_tokens_input,
                        "output": waf_tokens_output,
                        "total": waf_tokens_total,
                        "output_rate": waf_rate,
                        "runtime_rate": waf_runtime_rate,
                        "calls": token_summary["agents"].get("WAFAgent", {}).get("calls", 0),
                        "gen_time": waf_gen_time,
                        "runtime": waf_runtime,
                        "desc": "DEBUG6: From WAF analysis through tamper selection"
                    }
                ]
                
                # 在处理完所有智能体数据后重新计算总运行时间
                # 获取各智能体的最新运行时间值
                env_runtime = agents_data[0]["runtime"]
                vote_runtime = agents_data[1]["runtime"]
                waf_runtime = agents_data[2]["runtime"]
                # print(f"Tamper_DEBUG_20: waf_runtime from agents_data={waf_runtime:.2f}")
                # print(f"Tamper_DEBUG_21: agents_data[2] contents: {agents_data[2]}")
                
                # 检查waf_runtime是否有效，若无效则尝试从agent_runtimes中获取
                if waf_runtime <= 0 and "WAFAgent" in agent_runtimes and agent_runtimes["WAFAgent"] > 0:
                    waf_runtime = agent_runtimes["WAFAgent"]
                    print(f"Tamper_DEBUG_26: waf_runtime undefined; using agent_runtimes value {waf_runtime:.2f}")
                    # Update agents_data to keep values consistent
                    agents_data[2]["runtime"] = waf_runtime
                
                # 重新计算总运行时间
                if actual_duration is not None:
                    total_runtime = actual_duration
                else:
                    total_runtime = env_runtime + vote_runtime + waf_runtime
                total_runtime_display = total_runtime
                
                # 更新token_summary中的总运行时间
                token_summary["total"]["elapsed_seconds"] = total_runtime
                
                # 更新总运行token速率
                total_runtime_rate = total_all_tokens / total_runtime if total_runtime > 0 else 0
                
                self.console.print(f"[bold magenta]Final combined runtime: {env_runtime:.2f} + {vote_runtime:.2f} + {waf_runtime:.2f} = {total_runtime:.2f}s[/]")
                
                for agent in agents_data:
                    runtime_str = f"{agent['runtime']:.2f}" if agent['runtime'] > 0 else "Not invoked"
                    print(f"runtime_str: {runtime_str}")
                    f.write(f"| {agent['name']} | {agent['input']:,} | {agent['output']:,} | {agent['total']:,} | {agent['output_rate']:.2f} | {agent['runtime_rate']:.2f} | {agent['calls']} | {agent['gen_time']:.2f} | {runtime_str} | {agent['desc']} |\n")
                                
                # 添加合计行 - 使用更新后的总运行时间
                f.write(f"| **Total** | **{total_input_tokens:,}** | **{total_output_tokens:,}** | **{total_all_tokens:,}** | **{total_rate:.2f}** | **{total_runtime_rate:.2f}** | **{token_summary['total']['calls']}** | **{total_gen_time:.2f}** | **{total_runtime_display:.2f}** | |\n")
            
            if display:
                self.console.print(f"[bold green]Token usage exported to Markdown: {md_report_file}[/]")
            
            # 生成Excel报告 - 不再使用时间戳
            try:
                import pandas as pd
                # 使用标准化路径命名
                if hasattr(self, 'results_manager') and hasattr(self, 'test_id') and self.test_id:
                    excel_file = self.results_manager.get_token_file_path(self.test_id, "xlsx")
                    # 确保目录存在
                    os.makedirs(os.path.dirname(excel_file), exist_ok=True)
                else:
                    # 传统方式
                    excel_file = os.path.join(self.log_dir, "token_summary.xlsx")
                
                # 准备Excel数据 - 确保使用最新的总运行时间
                excel_data = {
                    "agent": ["Agent", "ENVAgent", "VoteAgent", "WAFAgent", "Total"],
                    "tokens_input": ["Input Tokens", env_tokens_input, vote_tokens_input, waf_tokens_input, total_input_tokens],
                    "tokens_output": ["Output Tokens", env_tokens_output, vote_tokens_output, waf_tokens_output, total_output_tokens],
                    "tokens_total": ["Total Tokens", env_tokens_total, vote_tokens_total, waf_tokens_total, total_all_tokens],
                    "output_rate": ["Output Rate (tokens/s)", env_rate, vote_rate, waf_rate, total_rate],
                    "runtime_rate": ["Runtime Token Rate (tokens/s)", env_runtime_rate, vote_runtime_rate, waf_runtime_rate, total_runtime_rate],
                    "calls": ["API Calls", token_summary["agents"].get("ENVAgent", {}).get("calls", 0), 
                              token_summary["agents"].get("VoteAgent", {}).get("calls", 0), 
                              token_summary["agents"].get("WAFAgent", {}).get("calls", 0), 
                              token_summary['total']['calls']],
                    "gen_time": ["Generation Time (s)", env_gen_time, vote_gen_time, waf_gen_time, total_gen_time],
                    "runtime": ["Runtime (s)", agents_data[0]["runtime"], 
                               agents_data[1]["runtime"], 
                               agents_data[2]["runtime"], 
                               total_runtime],
                    "description": ["Notes", "From initialization through parameter extraction", "From parameter ranking through SQLMap command generation", 
                                  "DEBUG7: From WAF analysis through tamper selection", ""]
                }
                
                # 在此处获取Excel数据中正确的waf_runtime并更新总运行时间
                correct_waf_runtime = excel_data["runtime"][3]  # 索引3为WAFAgent行
                if correct_waf_runtime > 0 and waf_runtime == 0:
                    waf_runtime = correct_waf_runtime
                    self.console.print(f"[bold magenta]WAFAgent runtime updated from Excel data: {waf_runtime:.2f}s[/]")
                    
                    # 更新总运行时间
                    total_runtime = env_runtime + vote_runtime + waf_runtime
                    total_runtime_display = total_runtime
                    
                    # 更新token_summary中的总运行时间
                    token_summary["total"]["elapsed_seconds"] = total_runtime
                    token_summary["agents"]["WAFAgent"]["elapsed_seconds"] = waf_runtime
                    
                    # 重新计算总运行token速率
                    total_runtime_rate = total_all_tokens / total_runtime if total_runtime > 0 else 0
                    
                    # 重新计算waf的runtime_rate
                    waf_runtime_rate = waf_tokens_total / waf_runtime if waf_runtime > 0 else 0
                    
                    # 更新Excel数据
                    excel_data["runtime"][4] = total_runtime  # 更新合计行的运行时间
                    excel_data["runtime_rate"][3] = waf_runtime_rate  # 更新WAFAgent的运行Token速率
                    excel_data["runtime_rate"][4] = total_runtime_rate  # 更新合计行的运行Token速率
                    
                    # 如果表格已经输出，修复不会改变已经显示的表格，但至少会修正报告文件
                    self.console.print(f"[bold magenta]Adjusted runtime calculation: {env_runtime:.2f} + {vote_runtime:.2f} + {waf_runtime:.2f} = {total_runtime:.2f}s[/]")
                
                # 创建Excel
                with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
                    pd.DataFrame(excel_data).to_excel(writer, sheet_name='Token Summary', index=False)
                
                if display:
                    self.console.print(f"[bold green]Token usage exported to Excel: {excel_file}[/]")
            except ImportError:
                if display:
                    self.console.print("[yellow]Warning: Unable to export Excel report; install pandas with `pip install pandas`[/]")
            except Exception as e:
                if display:
                    self.console.print(f"[yellow]Warning: Failed to export Excel report: {str(e)}[/]")
            
            # 返回汇总数据，便于批处理使用
            # 确保将正确的waf_runtime值包含在返回数据中
            return {
                "token_summary": token_summary,
                "agent_runtimes": {
                    "ENVAgent": env_runtime,
                    "VoteAgent": vote_runtime,
                    "WAFAgent": waf_runtime
                },
                "total_runtime": total_runtime,
                "total_gen_time": total_gen_time,
                "total_output_tokens": total_output_tokens,
                "total_input_tokens": total_input_tokens,
                "total_all_tokens": total_all_tokens,
                "token_table_content": token_table_content,  # Provide table content for batch workflows
                "waf_runtime": waf_runtime  # Explicit WAFAgent runtime
            }
            
        return None

    def _register_all_token_trackers(self):
        """Register all token trackers with the global registry."""
        # Import global token tracker utilities
        from utils.token_tracker import global_token_tracker, TokenTracker
        
        # Register primary SQLi token tracker (not shown in reports)
        # if hasattr(self, 'token_tracker') and hasattr(self.functions, 'register_agent_tracker'):
        #     self.functions.register_agent_tracker("SQLiMain", self.token_tracker)
        
        # Ensure primary tracker has waf_runtime attribute
        if not hasattr(self.token_tracker, 'waf_runtime'):
            self.token_tracker.waf_runtime = 0
        
        # Register ENVAgent tracker
        if hasattr(self, 'env') and hasattr(self.env, 'token_tracker'):
            self.functions.register_agent_tracker("ENVAgent", self.env.token_tracker)
        
        # Register VoteAgent tracker
        if hasattr(self, 'vote') and self.vote and hasattr(self.vote, 'token_tracker'):
            self.functions.register_agent_tracker("VoteAgent", self.vote.token_tracker)
        
        # WAFAgent tracker registration
        try:
            # 检查当前URL测试是否使用WAFAgent
            use_waf = getattr(self, 'use_waf', False)
            # 检查是否在批处理模式
            is_batch = getattr(self, 'batch', False)
            
            if not use_waf:
                # No WAFAgent usage for this URL; register empty tracker
                empty_tracker = TokenTracker("WAFAgent")
                # Reset statistics explicitly
                empty_tracker.token_counts = {"input": 0, "output": 0, "total": 0}
                empty_tracker.api_calls = 0
                empty_tracker.total_generation_time = 0
                empty_tracker.generation_times = []
                # Record zero WAFAgent runtime
                empty_tracker.waf_runtime = 0
                
                # Overwrite any existing WAFAgent tracker
                global_token_tracker.register_agent_tracker("WAFAgent", empty_tracker)
                # Register with SQLi functions helper
                self.functions.register_agent_tracker("WAFAgent", empty_tracker)
                
                # Reset local waf_runtime attribute
                if hasattr(self, 'waf_runtime'):
                    self.waf_runtime = 0
                    self.console.print(f"[dim]Reset self.waf_runtime=0 because WAFAgent is unused for this URL[/]")
                
                # Provide debug output in batch mode
                if is_batch:
                    # Force removal from global tracker map
                    if "WAFAgent" in global_token_tracker.agent_trackers:
                        global_token_tracker.agent_trackers["WAFAgent"] = empty_tracker
                        # Keep registration set consistent
                        if "WAFAgent" in global_token_tracker.registered_agents:
                            global_token_tracker.registered_agents.remove("WAFAgent")
                            global_token_tracker.registered_agents.add("WAFAgent")
            elif use_waf:
                # 当前URL测试使用WAFAgent
                # 检查全局token_tracker中是否已经有WAFAgent
                waf_stats = global_token_tracker.get_agent_stats("WAFAgent")
                
                if waf_stats:
                    # Determine whether real data exists
                    has_real_data = (waf_stats.get("tokens", {}).get("output", 0) > 0 or 
                                    waf_stats.get("calls", 0) > 0)
                    
                    if has_real_data:
                        self.console.print("[dim]Reusing existing WAFAgent token tracker with real data[/]")
                    else:
                        # Search injection results for tracker data
                        if hasattr(self, 'injection_results'):
                            for param, result in self.injection_results.items():
                                if 'waf_agent' in result and hasattr(result['waf_agent'], 'token_tracker'):
                                    self.functions.register_agent_tracker("WAFAgent", result['waf_agent'].token_tracker)
                                    self.console.print("[dim]Registered WAFAgent tracker from current injection results[/]")
                                    break
                        elif hasattr(self, 'vote') and self.vote and hasattr(self.vote, 'injection_results'):
                            for param, result in self.vote.injection_results.items():
                                if 'waf_agent' in result and hasattr(result['waf_agent'], 'token_tracker'):
                                    self.functions.register_agent_tracker("WAFAgent", result['waf_agent'].token_tracker)
                                    self.console.print("[dim]Registered WAFAgent tracker from VoteAgent results[/]")
                                    break
                        else:
                            # Create basic placeholder tracker
                            self.console.print("[dim]No real WAFAgent data found; registering placeholder tracker[/]")
                            waf_tracker = TokenTracker("WAFAgent")
                            self.functions.register_agent_tracker("WAFAgent", waf_tracker)
                else:
                    # No WAFAgent tracker registered globally
                    found_instance = False
                    if not found_instance:
                        self.console.print("[dim]WAFAgent tracker absent globally; registering placeholder[/]")
                        waf_tracker = TokenTracker("WAFAgent")
                        self.functions.register_agent_tracker("WAFAgent", waf_tracker)
        except Exception as e:
            self.console.print(f"[dim]Error while registering WAFAgent token tracker: {str(e)}[/]")

def batch_test_urls(url_list_file, args):
    """批量测试多个URL的SQL注入
    
    参数:
        url_list_file: URL列表文件路径
        args: 命令行参数
    """
    # 初始化控制台
    console = rich.console.Console()
    
    # 读取URL列表
    try:
        with open(url_list_file, "r") as f:
            urls = [line.strip() for line in f.readlines() if line.strip() and not line.strip().startswith("#")]
    except Exception as e:
        console.print(f"[bold red]URL文件读取错误: {str(e)}[/]")
        return

    console.print(f"从文件加载URLs: {url_list_file}")
    
    # 创建批量测试结果目录
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    batch_dir = os.path.join("Results", f"batch_results_{timestamp}")
    os.makedirs(batch_dir, exist_ok=True)
    
    # 创建日志目录
    batch_log_dir = os.path.join(batch_dir, "logs")
    os.makedirs(batch_log_dir, exist_ok=True)
    
    # 设置日志文件
    batch_log = os.path.join(batch_log_dir, f"batch_terminal_{timestamp}.log")
    console = LoggingConsole(log_file_path=batch_log)
    console.print(f"日志记录已启动: {batch_log}")
    
    console.print(f"开始批量测试 {len(urls)} 个URL")
    console.print(f"结果将保存在: {batch_dir}")
    
    # 显示模型信息
    model = args.model if args.model else "deepseek-chat"
    console.print(f"使用模型: {model}")
    
    # 初始化结果列表
    results = []
    
    # 初始化各种统计变量
    waf_runtime_sum = 0
    total_gen_time = 0  # 初始化total_gen_time变量，避免未定义错误
    total_sqlmap_exec_time = 0
    
    # 用于收集所有URL的token统计信息
    all_token_stats = {
        "ENVAgent": {"tokens_input": 0, "tokens_output": 0, "tokens_total": 0, "calls": 0, "runtime": 0, "gen_time": 0, "output_rate": 0, "runtime_rate": 0},
        "VoteAgent": {"tokens_input": 0, "tokens_output": 0, "tokens_total": 0, "calls": 0, "runtime": 0, "gen_time": 0, "output_rate": 0, "runtime_rate": 0},
        "WAFAgent": {"tokens_input": 0, "tokens_output": 0, "tokens_total": 0, "calls": 0, "runtime": 0, "gen_time": 0, "output_rate": 0, "runtime_rate": 0},
        "total": {"tokens_input": 0, "tokens_output": 0, "tokens_total": 0, "calls": 0, "runtime": 0, "gen_time": 0, "output_rate": 0, "runtime_rate": 0}
    }
    
    # 保存每个URL的token统计表格内容
    url_token_tables = []
    
    # 打印批处理信息
    console.print(f"[bold blue]开始批量测试 {len(urls)} 个URL[/]")
    console.print(f"[blue]结果将保存在: {batch_dir}[/]")
    console.print(f"[blue]使用模型: {args.model}[/]")
    
    # 跟踪使用WAFAgent的URL数量
    urls_using_waf = 0
    if args.use_waf:
        urls_using_waf = len(urls)  # 所有URL都使用WAFAgent
        console.print(f"[bold cyan]所有 {urls_using_waf} 个URL将使用WAFAgent[/]")
    else:
        console.print(f"[bold yellow]批处理模式: 所有URL不使用WAFAgent[/]")
    
    # 在批处理开始前强制清除全局token跟踪器中的旧数据
    try:
        from utils.token_tracker import global_token_tracker, TokenTracker
        
        
        # 强制清除WAFAgent数据，避免上一次运行的残留
        empty_tracker = TokenTracker("WAFAgent")
        empty_tracker.token_counts = {"input": 0, "output": 0, "total": 0}
        empty_tracker.api_calls = 0
        empty_tracker.total_generation_time = 0
        empty_tracker.generation_times = []
        
        # 直接覆盖全局token跟踪器中的WAFAgent数据
        if "WAFAgent" in global_token_tracker.agent_trackers:
            console.print(f"[bold yellow]批处理开始: 清除全局token跟踪器中的旧WAFAgent数据[/]")
            global_token_tracker.agent_trackers["WAFAgent"] = empty_tracker
            
            # 确保注册表中也正确设置
            if "WAFAgent" in global_token_tracker.registered_agents:
                global_token_tracker.registered_agents.remove("WAFAgent")
                global_token_tracker.registered_agents.add("WAFAgent")
    except Exception as e:
        pass
    
    # 在每个URL测试之前重置的waf运行时间总和
    waf_runtime_sum = 0
    
    # 用于存储所有URL的测试结果
    results = []
    
    for i, url in enumerate(urls):
        console.print(f"\n[bold cyan][{i+1}/{len(urls)}] 测试URL: {url}[/]")
        
        # 在每个新URL测试前清除全局token跟踪器中的WAFAgent数据
        # 无论是否使用WAFAgent，都重置数据保证每个URL测试独立
        try:
            from utils.token_tracker import global_token_tracker, TokenTracker
            
            # 创建空的WAFAgent token跟踪器
            empty_tracker = TokenTracker("WAFAgent")
            empty_tracker.token_counts = {"input": 0, "output": 0, "total": 0}
            empty_tracker.api_calls = 0
            empty_tracker.total_generation_time = 0
            empty_tracker.generation_times = []
            empty_tracker.elapsed_seconds = 0  # 确保经过时间也被重置
            
            # 直接覆盖全局token跟踪器中的WAFAgent数据
            if "WAFAgent" in global_token_tracker.agent_trackers:
                global_token_tracker.agent_trackers["WAFAgent"] = empty_tracker
                
                # 确保注册表中也正确设置
                if "WAFAgent" in global_token_tracker.registered_agents:
                    global_token_tracker.registered_agents.remove("WAFAgent")
                    global_token_tracker.registered_agents.add("WAFAgent")
        except Exception as e:
            pass
        
        # 只有当不使用WAFAgent时才需要显示额外提示
        if not args.use_waf:
            console.print(f"[dim]当前URL不使用WAFAgent，WAFAgent数据已重置为0[/]")

        # 为每个URL创建单独的日志目录
        url_log_dir = os.path.join(batch_dir, f"url_{i+1}")
        os.makedirs(url_log_dir, exist_ok=True)
        
        # 记录每个URL的结果
        result = {
            "url": url,
            "success": False,
            "log_path": url_log_dir,
            "duration": 0,
            "error": None,
            "token_stats": {},  # 添加记录token统计的字段
            "token_table_content": ""  # 添加记录token统计表格内容的字段
        }
        
        try:
            # 记录开始时间
            start_time = time.time()
            
            # 创建SQL注入测试实例
            sqli = SQLi(
                url=url,
                log_dir=url_log_dir,
                model=args.model,
                reasoning_model=args.reasoning_model,
                general_model=args.general_model,
                batch=True,  # 批处理模式中强制使用批处理
                use_langfuse_logging=args.use_langfuse,
                test_db=args.test_db,
                gen_report=args.gen_report,
                show_task_tree=not args.no_task_tree,
                use_vote_agent=not args.no_vote_agent,
                use_waf=args.use_waf,
                cookie=getattr(args, 'cookie', None)
            )
            
            # 开始测试
            try:
                result_value = sqli.start_testing()
                # 处理返回值可能是布尔值而不是元组的情况
                if isinstance(result_value, tuple) and len(result_value) == 2:
                    success, log_path = result_value
                else:
                    # 如果只返回了一个布尔值，则保存成功状态，log_path设置为None
                    success = bool(result_value)
                    log_path = None
            except Exception as e:
                console.print(f"[bold red]执行start_testing时出错: {str(e)}[/]")
                success = False
                log_path = None
            
            # 获取token使用统计 - 不再需要重新显示，只需要获取数据
            if hasattr(sqli, 'token_stats'):
                # 直接使用sqli对象中存储的token_stats
                token_stats = sqli.token_stats
                console.print(f"[dim]已从sqli.token_stats获取token统计信息[/]")
                
                # 如果当前URL不使用WAFAgent，确保token_stats中的WAFAgent数据为0
                if not args.use_waf and "token_summary" in token_stats and "agents" in token_stats["token_summary"]:
                    if "WAFAgent" in token_stats["token_summary"]["agents"]:
                        
                        # 将WAFAgent相关数据强制设为0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["tokens"]["input"] = 0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["tokens"]["output"] = 0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["tokens"]["total"] = 0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["calls"] = 0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["generation_seconds"] = 0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["elapsed_seconds"] = 0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["rate"] = 0
                
                # 如果当前URL不使用WAFAgent，确保agent_runtimes中不包含WAFAgent
                if not args.use_waf and "agent_runtimes" in token_stats:
                    if "WAFAgent" in token_stats["agent_runtimes"]:
                        console.print(f"[bold yellow]当前URL不使用WAFAgent，从agent_runtimes中删除WAFAgent[/]")
                        token_stats["agent_runtimes"].pop("WAFAgent")
            else:
                # 如果没有存储的token_stats才调用display_token_usage
                token_stats = getattr(sqli, 'display_token_usage', lambda display=False: None)(display=False)
                console.print(f"[dim]已通过display_token_usage获取token统计信息[/]")
                
                # 同样确保不使用WAFAgent时数据为0
                if not args.use_waf and token_stats and "token_summary" in token_stats and "agents" in token_stats["token_summary"]:
                    if "WAFAgent" in token_stats["token_summary"]["agents"]:
                        
                        # 将WAFAgent相关数据强制设为0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["tokens"]["input"] = 0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["tokens"]["output"] = 0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["tokens"]["total"] = 0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["calls"] = 0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["generation_seconds"] = 0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["elapsed_seconds"] = 0
                        token_stats["token_summary"]["agents"]["WAFAgent"]["rate"] = 0
                
                # 修复: 确保token_stats中没有不正确的WAFAgent数据
                # 如果当前URL没有使用WAFAgent，但token_stats中依然有非0的WAFAgent数据，则强制清除
                if args.use_waf == False and token_stats and "token_summary" in token_stats and "agents" in token_stats["token_summary"]:
                    waf_agent_data = token_stats["token_summary"]["agents"].get("WAFAgent", {})
                    if waf_agent_data:
                        # 检查是否存在非0值
                        waf_tokens_total = waf_agent_data.get("tokens", {}).get("total", 0)
                        if waf_tokens_total > 0:
                            console.print(f"[bold red]检测到不正确的WAFAgent数据: tokens.total={waf_tokens_total}，强制重置为0[/]")
                            # 重置所有WAFAgent数据为0
                            token_stats["token_summary"]["agents"]["WAFAgent"]["tokens"]["input"] = 0
                            token_stats["token_summary"]["agents"]["WAFAgent"]["tokens"]["output"] = 0
                            token_stats["token_summary"]["agents"]["WAFAgent"]["tokens"]["total"] = 0
                            token_stats["token_summary"]["agents"]["WAFAgent"]["calls"] = 0
                            token_stats["token_summary"]["agents"]["WAFAgent"]["generation_seconds"] = 0
                            token_stats["token_summary"]["agents"]["WAFAgent"]["elapsed_seconds"] = 0
                            token_stats["token_summary"]["agents"]["WAFAgent"]["rate"] = 0

            if token_stats:
                result["token_stats"] = token_stats
                
                # 手动更新汇总统计信息
                if "token_summary" in token_stats:
                    for agent, data in token_stats["token_summary"]["agents"].items():
                        if agent in all_token_stats:
                            # 特殊处理WAFAgent数据
                            if agent == "WAFAgent" and not args.use_waf:
                                # 不使用WAFAgent的URL，跳过累加该URL的WAFAgent数据
                                console.print(f"[bold yellow]跳过累加不使用WAFAgent的URL数据到汇总统计中[/]")
                                continue  # 只在不使用WAFAgent时跳过
                            
                            # 收集输入和输出tokens
                            tokens_input = data.get("tokens", {}).get("input", 0)
                            tokens_output = data.get("tokens", {}).get("output", 0)
                            tokens_total = tokens_input + tokens_output
                            
                            all_token_stats[agent]["tokens_input"] += tokens_input
                            all_token_stats[agent]["tokens_output"] += tokens_output
                            all_token_stats[agent]["tokens_total"] += tokens_total
                            all_token_stats[agent]["calls"] += data.get("calls", 0)
                            all_token_stats[agent]["gen_time"] += data.get("generation_seconds", 0)
                    
                    # 更新总计token - 从各智能体的累加统计中计算
                    env_input = all_token_stats["ENVAgent"]["tokens_input"]
                    env_output = all_token_stats["ENVAgent"]["tokens_output"]
                    vote_input = all_token_stats["VoteAgent"]["tokens_input"]
                    vote_output = all_token_stats["VoteAgent"]["tokens_output"]
                    waf_input = all_token_stats["WAFAgent"]["tokens_input"]
                    waf_output = all_token_stats["WAFAgent"]["tokens_output"]
                    
                    # 如果不使用WAFAgent，确保不计入WAFAgent的token
                    if not args.use_waf:
                        all_token_stats["total"]["tokens_input"] = env_input + vote_input
                        all_token_stats["total"]["tokens_output"] = env_output + vote_output
                        all_token_stats["total"]["tokens_total"] = (env_input + vote_input) + (env_output + vote_output)
                        console.print(f"[dim]更新总计token（不包含WAFAgent）: 输入={env_input + vote_input}, 输出={env_output + vote_output}[/]")
                    else:
                        all_token_stats["total"]["tokens_input"] = env_input + vote_input + waf_input
                        all_token_stats["total"]["tokens_output"] = env_output + vote_output + waf_output
                        all_token_stats["total"]["tokens_total"] = (env_input + vote_input + waf_input) + (env_output + vote_output + waf_output)
                        console.print(f"[dim]更新总计token（包含WAFAgent）: 输入={env_input + vote_input + waf_input}, 输出={env_output + vote_output + waf_output}[/]")
                
                # 更新运行时间
                if "agent_runtimes" in token_stats:
                    for agent, runtime in token_stats["agent_runtimes"].items():
                        if agent in all_token_stats:
                            # 特殊处理WAFAgent运行时间
                            if agent == "WAFAgent" and not args.use_waf:
                                # 不使用WAFAgent的URL，跳过累加运行时间
                                console.print(f"[bold yellow]跳过累加不使用WAFAgent的运行时间到汇总统计中[/]")
                                continue
                            
                            all_token_stats[agent]["runtime"] += runtime
                
                # 更新SQLMap执行时间
                if "sqlmap_execution_time" in token_stats:
                    sqlmap_exec_time = token_stats["sqlmap_execution_time"]
                    total_sqlmap_exec_time += sqlmap_exec_time
            
            # 记录结束时间和总耗时
            end_time = time.time()
            duration = end_time - start_time
            
            # 更新结果
            result["success"] = success
            result["duration"] = duration
            
            # 记录成功
            with open(os.path.join(batch_dir, "success.txt"), "a") as f:
                f.write(f"{url}\n")
                
            console.print(f"[bold green]完成测试: {url} - 耗时: {duration:.2f}秒[/]")
                
        except Exception as e:
            import traceback
            
            # 记录结束时间和总耗时
            end_time = time.time()
            duration = end_time - start_time if 'start_time' in locals() else 0
            
            # 更新结果
            result["success"] = False
            result["duration"] = duration
            result["error"] = str(e)
            
            # 记录失败
            with open(os.path.join(batch_dir, "failed.txt"), "a") as f:
                f.write(f"{url} - 错误: {str(e)}\n")
            
            # 记录详细错误信息
            with open(os.path.join(url_log_dir, "error.log"), "w") as f:
                f.write(f"URL: {url}\n")
                f.write(f"错误: {str(e)}\n")
                f.write(traceback.format_exc())
            
            console.print(f"[bold red]测试URL失败: {url}[/]")
            console.print(f"[red]错误: {str(e)}[/]")
        
        # 添加本次测试结果到结果列表
        results.append(result)
        
        # 将URL的token数据添加到url_token_tables列表中
        if "token_stats" in result:
            url_token_data = {
                "index": i+1,
                "url": url,
                "token_data": result["token_stats"].get("token_summary", {})
            }
            url_token_tables.append(url_token_data)
            console.print(f"[dim]已添加URL {i+1} 的token统计到详细表格数据[/]")
    
    # 生成汇总表格
    console.print("\n[bold green]批量测试完成! 正在生成汇总报告...[/]")
    
    # 生成测试结果表格
    table = Table(title="SQL注入批量测试结果汇总")
    table.add_column("序号", justify="right", style="cyan")
    table.add_column("URL", style="blue")
    table.add_column("结果", style="green")
    table.add_column("耗时(秒)", justify="right")
    table.add_column("输出Token", justify="right", style="yellow")
    table.add_column("日志路径", style="dim")
    
    # 汇总Markdown报告内容
    markdown_report = f"""# SQL注入批量测试结果汇总

## 测试信息
- **测试时间**: {timestamp}
- **测试URL数量**: {len(urls)}
- **成功数量**: {sum(1 for r in results if r['success'])}
- **失败数量**: {sum(1 for r in results if not r['success'])}
- **使用模型**: {args.model}
- **总输出Token**: {all_token_stats["total"]["tokens_output"]:,}
- **总API调用次数**: {all_token_stats["total"]["calls"]}
- **总生成时间**: {all_token_stats["total"]["gen_time"]:.2f} 秒
- **总运行时间**: {all_token_stats["total"]["runtime"]:.2f} 秒

## 测试结果

| 序号 | URL | 结果 | 耗时(秒) | 输出Token | 备注 |
|------|-----|------|----------|-----------|------|
"""
    
    # 添加每个测试结果
    for i, result in enumerate(results):
        # 设置状态文本和样式
        status = "成功" if result['success'] else "失败"
        status_style = "green" if result['success'] else "red"
        
        # 获取token输出量
        token_output = 0
        if "token_stats" in result:
            if "total_output_tokens" in result["token_stats"]:
                token_output = result["token_stats"]["total_output_tokens"]
            elif "token_summary" in result["token_stats"]:
                # 兼容旧版本，累加所有智能体的输出token
                for agent, data in result["token_stats"]["token_summary"]["agents"].items():
                    token_output += data.get("tokens", {}).get("output", 0)
        
        # 添加到表格
        table.add_row(
            str(i+1),
            result['url'],
            f"[{status_style}]{status}[/{status_style}]",
            f"{result['duration']:.2f}" if result['duration'] > 0 else "N/A",
            f"{token_output:,}" if token_output > 0 else "N/A",
            result['log_path'] if result['log_path'] else "N/A"
        )
        
        # 格式化持续时间
        duration_str = f"{result['duration']:.2f}" if result['duration'] > 0 else "N/A"
        error_str = result['error'] if result['error'] else '-'
        token_str = f"{token_output:,}" if token_output > 0 else "N/A"
        
        # 添加到Markdown报告
        markdown_report += f"| {i+1} | {result['url']} | {status} | {duration_str} | {token_str} | {error_str} |\n"
    
    # 添加详细信息部分
    markdown_report += """
## 详细测试信息

"""

    for i, result in enumerate(results):
        # 格式化持续时间
        duration_str = f"{result['duration']:.2f}" if result['duration'] > 0 else "N/A"
        
        # 获取token输出量
        token_output = 0
        if "token_stats" in result:
            if "total_output_tokens" in result["token_stats"]:
                token_output = result["token_stats"]["total_output_tokens"]
            elif "token_summary" in result["token_stats"]:
                # 累加所有智能体的输出token
                for agent, data in result["token_stats"]["token_summary"]["agents"].items():
                    token_output += data.get("tokens", {}).get("output", 0)
        token_str = f"{token_output:,}" if token_output > 0 else "N/A"
        
        markdown_report += f"""### URL {i+1}: {result['url']}
- **结果**: {"成功" if result['success'] else "失败"}
- **耗时**: {duration_str} 秒
- **输出Token**: {token_str}
- **日志路径**: {result['log_path']}
"""
        if result['error']:
            markdown_report += f"- **错误信息**: {result['error']}\n"
        
        markdown_report += "\n"
    
    # 写入Markdown报告
    with open(os.path.join(batch_dir, "summary_report.md"), 'w', encoding='utf-8') as f:
        f.write(markdown_report)
    
    # 打印表格
    console.print(table)
    console.print(f"[bold green]汇总报告已保存到: {os.path.join(batch_dir, 'summary_report.md')}[/]")
    
    # 生成并显示汇总Token统计表格
    token_table = Table(title="批量测试Token使用统计与运行时间汇总", show_header=True, header_style="bold cyan", width=150)
    token_table.add_column("智能体", style="cyan", width=25)
    token_table.add_column("输入Token总量", justify="right", style="green", width=15)
    token_table.add_column("输出Token总量", justify="right", style="green", width=15)
    token_table.add_column("总Token总量", justify="right", style="green", width=15)
    token_table.add_column("API调用总次数", justify="right", style="yellow", width=15)
    token_table.add_column("生成时间总计(秒)", justify="right", style="blue", width=15)
    token_table.add_column("运行时间总计(秒)", justify="right", style="magenta", width=15)
    token_table.add_column("平均每URL输出Token", justify="right", style="green", width=15)
    token_table.add_column("输出速率 (tokens/秒)", justify="right", style="yellow", width=15)
    token_table.add_column("运行Token速率 (tokens/秒)", justify="right", style="yellow", width=15)
    
    # 计算平均值
    url_count = len(urls)
    
    # 遍历所有结果，从中收集WAFAgent运行时间
    waf_runtime_sum = 0  # 初始化WAFAgent运行时间总和
    waf_runtime_count = 0  # 初始化WAFAgent计数器
    
    # 修改为累加所有WAFAgent运行时间值，而不是只取最大值
    for result in results:
        if "token_stats" in result and "agent_runtimes" in result["token_stats"]:
            if "WAFAgent" in result["token_stats"]["agent_runtimes"]:
                waf_runtime = result["token_stats"]["agent_runtimes"]["WAFAgent"]
                # 累加所有URL的WAFAgent运行时间
                waf_runtime_sum += waf_runtime
                waf_runtime_count += 1
                console.print(f"[bold magenta]累加WAFAgent运行时间: +{waf_runtime:.2f}秒, 当前总计={waf_runtime_sum:.2f}秒[/]")
        
        # 还要检查直接在结果中的waf_runtime字段
        elif "token_stats" in result and "waf_runtime" in result["token_stats"] and result["token_stats"]["waf_runtime"] > 0:
            waf_runtime = result["token_stats"]["waf_runtime"]
            waf_runtime_sum += waf_runtime
            waf_runtime_count += 1
            console.print(f"[bold magenta]从token_stats直接字段中累加WAFAgent运行时间: +{waf_runtime:.2f}秒, 当前总计={waf_runtime_sum:.2f}秒[/]")
    
    # 为每个智能体计算速率 - 使用累加后的总运行时间
    for agent in ["ENVAgent", "VoteAgent", "WAFAgent"]:
        agent_stats = all_token_stats[agent]
        tokens_output = agent_stats["tokens_output"]
        tokens_total = agent_stats["tokens_total"]
        gen_time = agent_stats["gen_time"]
        runtime = agent_stats["runtime"]
        
        # 如果是WAFAgent且我们有运行时间
        if agent == "WAFAgent" and waf_runtime_sum > 0:
            # 无论当前runtime是否为0，都更新为收集到的实际运行时间
            runtime = waf_runtime_sum
            agent_stats["runtime"] = runtime
            console.print(f"[bold green]更新WAFAgent运行时间: {runtime:.2f}秒 (来自{waf_runtime_count}个URL)[/]")
        elif agent == "WAFAgent" and waf_runtime_sum == 0:
            # 如果没有累加到WAFAgent运行时间，确保其为0
            runtime = 0
            agent_stats["runtime"] = 0
            console.print(f"[dim]未找到有效的WAFAgent运行时间，设置为0[/]")
        
        # 计算输出速率 (避免除以零)
        if gen_time > 0:
            output_rate = tokens_output / gen_time
        else:
            output_rate = 0
        agent_stats["output_rate"] = output_rate
        
        # 计算运行Token速率 (避免除以零或异常值)
        if runtime > 0:
            runtime_rate = tokens_total / runtime
            if runtime_rate > 10000:  # 设置合理上限
                runtime_rate = 10000
        else:
            runtime_rate = 0
        agent_stats["runtime_rate"] = runtime_rate
    
    # 计算总计数据
    total_stats = all_token_stats["total"]
    total_tokens_output = total_stats["tokens_output"]
    total_tokens_total = total_stats["tokens_total"]
    
    # 计算总API调用次数
    total_calls = all_token_stats["ENVAgent"]["calls"] + all_token_stats["VoteAgent"]["calls"] + all_token_stats["WAFAgent"]["calls"]
    all_token_stats["total"]["calls"] = total_calls
    
    # 确保总生成时间包含所有智能体的生成时间
    env_gen_time = all_token_stats["ENVAgent"]["gen_time"]
    vote_gen_time = all_token_stats["VoteAgent"]["gen_time"]
    waf_gen_time = all_token_stats["WAFAgent"]["gen_time"]
    
    # 计算正确的总生成时间
    total_gen_time = env_gen_time + vote_gen_time + waf_gen_time
    
    # 更新总生成时间
    total_stats["gen_time"] = total_gen_time
    
    # 重新计算总运行时间，确保包含所有智能体的运行时间
    env_runtime = all_token_stats["ENVAgent"]["runtime"] 
    vote_runtime = all_token_stats["VoteAgent"]["runtime"]
    waf_runtime = all_token_stats["WAFAgent"]["runtime"]
    
    # 计算正确的总运行时间
    total_runtime = env_runtime + vote_runtime + waf_runtime
    
    # 更新总运行时间
    all_token_stats["total"]["runtime"] = total_runtime
    console.print(f"[bold magenta]已重新计算总运行时间: {total_runtime:.2f}秒 (包含WAFAgent: {waf_runtime:.2f}秒)[/]")
    console.print(f"[dim]运行时间明细: ENVAgent={env_runtime:.2f}秒, VoteAgent={vote_runtime:.2f}秒, WAFAgent={waf_runtime:.2f}秒[/]")
    
    # 计算总输出速率和总运行速率 (避免除以零)
    if total_gen_time > 0:
        total_stats["output_rate"] = total_tokens_output / total_gen_time
    else:
        total_stats["output_rate"] = 0
        
    if total_runtime > 0:
        runtime_rate = total_tokens_total / total_runtime
        if runtime_rate > 10000:  # 设置合理上限
            runtime_rate = 10000
        total_stats["runtime_rate"] = runtime_rate
    else:
        total_stats["runtime_rate"] = 0
    
    # 生成Token使用统计的Markdown报告
    token_markdown = f"""# SQL注入批量测试Token使用统计汇总

## 测试信息
- **测试时间**: {timestamp}
- **测试URL数量**: {url_count}
- **使用模型**: {args.model}
- **总输入Token**: {all_token_stats["total"]["tokens_input"]:,}
- **总输出Token**: {all_token_stats["total"]["tokens_output"]:,}
- **总Token总量**: {all_token_stats["total"]["tokens_total"]:,}
- **总API调用**: {all_token_stats["total"]["calls"]:,}
- **总生成时间**: {all_token_stats["total"]["gen_time"]:.2f} 秒
- **总运行时间**: {all_token_stats["total"]["runtime"]:.2f} 秒

## Token使用统计汇总

| 智能体 | 输入Token总量 | 输出Token总量 | 总Token总量 | API调用总次数 | 生成时间总计(秒) | 运行时间总计(秒) | 平均每URL输出Token | 输出速率 (tokens/秒) | 运行Token速率 (tokens/秒) |
|--------|---------------|---------------|-------------|---------------|------------------|------------------|---------------------|----------------------|---------------------------|
"""

    # 为Excel导出准备数据
    excel_data = {
        "智能体": [],
        "输入Token总量": [],
        "输出Token总量": [],
        "总Token总量": [],
        "API调用总次数": [],
        "生成时间总计(秒)": [],
        "运行时间总计(秒)": [],
        "平均每URL输出Token": [],
        "输出速率 (tokens/秒)": [],
        "运行Token速率 (tokens/秒)": []
    }
    
    # 跟踪SQLMap执行总时间
    total_sqlmap_exec_time = 0
    
    # 添加各智能体的数据行
    for agent in ["ENVAgent", "VoteAgent", "WAFAgent"]:
        display_name = {
            "ENVAgent": "ENVAgent",
            "VoteAgent": "VoteAgent",
            "WAFAgent": "WAFAgent"
        }.get(agent, agent)
        
        # 获取智能体统计信息
        agent_stats = all_token_stats[agent]
        tokens_input = agent_stats["tokens_input"]
        tokens_output = agent_stats["tokens_output"]
        tokens_total = agent_stats["tokens_total"]
        calls = agent_stats["calls"]
        runtime = agent_stats["runtime"]
        gen_time = agent_stats["gen_time"]
        
        # 计算平均值和速率
        avg_tokens = tokens_output / url_count if url_count > 0 else 0
        
        # 使用已计算的速率
        output_rate = agent_stats["output_rate"]
        runtime_rate = agent_stats["runtime_rate"]
        
        token_table.add_row(
            display_name,
            f"{tokens_input:,}",
            f"{tokens_output:,}",
            f"{tokens_total:,}",
            str(calls),
            f"{gen_time:.2f}",
            f"{runtime:.2f}",
            f"{avg_tokens:.2f}",
            f"{output_rate:.2f}",
            f"{runtime_rate:.2f}"
        )
        
        # 添加到Markdown
        token_markdown += f"| {display_name} | {tokens_input:,} | {tokens_output:,} | {tokens_total:,} | {calls} | {gen_time:.2f} | {runtime:.2f} | {avg_tokens:.2f} | {output_rate:.2f} | {runtime_rate:.2f} |\n"
        
        # 添加到Excel数据
        excel_data["智能体"].append(display_name)
        excel_data["输入Token总量"].append(tokens_input)
        excel_data["输出Token总量"].append(tokens_output)
        excel_data["总Token总量"].append(tokens_total)
        excel_data["API调用总次数"].append(calls)
        excel_data["生成时间总计(秒)"].append(gen_time)
        excel_data["运行时间总计(秒)"].append(runtime)
        excel_data["平均每URL输出Token"].append(avg_tokens)
        excel_data["输出速率 (tokens/秒)"].append(output_rate)
        excel_data["运行Token速率 (tokens/秒)"].append(runtime_rate)
    
    # # 收集SQLMap执行时间 (仅统计不显示在表格中)
    # total_sqlmap_exec_time = 0
    # for result in results:
    #     if "token_stats" in result and "sqlmap_execution_time" in result["token_stats"]:
    #         total_sqlmap_exec_time += result["token_stats"]["sqlmap_execution_time"]
    
    # 添加合计行
    total_tokens_input = all_token_stats["total"]["tokens_input"]
    total_tokens_output = all_token_stats["total"]["tokens_output"]
    total_tokens_total = all_token_stats["total"]["tokens_total"]
    total_calls = all_token_stats["total"]["calls"]
    
    # 确保总运行时间正确包含了WAFAgent的时间
    # 始终重新计算总运行时间，确保包含所有智能体的运行时间
    env_runtime = all_token_stats["ENVAgent"]["runtime"]
    vote_runtime = all_token_stats["VoteAgent"]["runtime"]
    waf_runtime = all_token_stats["WAFAgent"]["runtime"]
    
    # 确保WAFAgent运行时间不为0
    if waf_runtime <= 0 and waf_runtime_sum > 0:
        waf_runtime = waf_runtime_sum
        all_token_stats["WAFAgent"]["runtime"] = waf_runtime
        console.print(f"[bold yellow]修正WAFAgent运行时间: 0.00 → {waf_runtime:.2f}秒[/]")
    
    total_runtime = env_runtime + vote_runtime + waf_runtime
    all_token_stats["total"]["runtime"] = total_runtime
    console.print(f"[bold green]已重新计算总运行时间: {total_runtime:.2f}秒 (包含WAFAgent: {waf_runtime:.2f}秒)[/]")
    console.print(f"[dim]运行时间明细: ENVAgent={env_runtime:.2f}秒, VoteAgent={vote_runtime:.2f}秒, WAFAgent={waf_runtime:.2f}秒[/]")
    
    # 计算总输出速率
    total_gen_time = all_token_stats["total"]["gen_time"]
    total_output_rate = total_tokens_output / total_gen_time if total_gen_time > 0 else 0
    
    # 计算总运行Token速率
    total_runtime_rate = total_tokens_total / total_runtime if total_runtime > 0 else 0
    if total_runtime_rate > 10000:  # 设置合理上限
        total_runtime_rate = 10000
    
    avg_tokens_per_url = total_tokens_output / url_count if url_count > 0 else 0
    
    token_table.add_row(
        Text("合计", style="bold"),
        Text(f"{total_tokens_input:,}", style="bold green"),
        Text(f"{total_tokens_output:,}", style="bold green"),
        Text(f"{total_tokens_total:,}", style="bold green"),
        Text(str(total_calls), style="bold"),
        Text(f"{total_gen_time:.2f}", style="bold blue"),
        Text(f"{total_runtime:.2f}", style="bold magenta"),
        Text(f"{avg_tokens_per_url:.2f}", style="bold green"),
        Text(f"{total_output_rate:.2f}", style="bold yellow"),
        Text(f"{total_runtime_rate:.2f}", style="bold yellow")
    )
    
    # 添加到Markdown
    token_markdown += f"| **合计** | **{total_tokens_input:,}** | **{total_tokens_output:,}** | **{total_tokens_total:,}** | **{total_calls}** | **{total_gen_time:.2f}** | **{total_runtime:.2f}** | **{avg_tokens_per_url:.2f}** | **{total_output_rate:.2f}** | **{total_runtime_rate:.2f}** |\n"
    
    # 将总计添加到Excel数据
    excel_data["智能体"].append("合计")
    excel_data["输入Token总量"].append(total_tokens_input)
    excel_data["输出Token总量"].append(total_tokens_output)
    excel_data["总Token总量"].append(total_tokens_total)
    excel_data["API调用总次数"].append(total_calls)
    excel_data["生成时间总计(秒)"].append(total_gen_time)
    excel_data["运行时间总计(秒)"].append(total_runtime)
    excel_data["平均每URL输出Token"].append(avg_tokens_per_url)
    excel_data["输出速率 (tokens/秒)"].append(total_output_rate)
    excel_data["运行Token速率 (tokens/秒)"].append(total_runtime_rate)
    
    # 显示汇总表格
    console.print(token_table)
    
    # 保存Markdown报告
    token_summary_md = os.path.join(batch_log_dir, "token_summary.md")
    with open(token_summary_md, "w", encoding="utf-8") as f:
        f.write(token_markdown)
    console.print(f"[bold green]Token统计汇总已保存到: {token_summary_md}[/]")
    
    # 添加各URL详细Token使用情况
    token_markdown += f"""
## 各URL详细Token使用情况

| 序号 | URL | 输入Token | 输出Token | 总Token | 生成时间(秒) | 运行时间(秒) | 输出速率 (tokens/秒) | 运行Token速率 (tokens/秒) | 成功状态 |
|------|-----|-----------|-----------|---------|--------------|--------------|----------------------|---------------------------|----------|
"""

    # 为详细URL信息准备Excel数据
    url_excel_data = {
        "序号": [],
        "URL": [],
        "输入Token": [],
        "输出Token": [],
        "总Token": [],
        "生成时间(秒)": [],
        "运行时间(秒)": [],
        "输出速率 (tokens/秒)": [],
        "运行Token速率 (tokens/秒)": [],
        "成功状态": []
    }

    for i, result in enumerate(results):
        token_output = 0
        token_input = 0
        token_total = 0
        runtime_total = 0
        gen_time_total = 0
        sqlmap_exec_time = 0
        
        if "token_stats" in result:
            if "total_output_tokens" in result["token_stats"]:
                token_output = result["token_stats"]["total_output_tokens"]
            if "total_input_tokens" in result["token_stats"]:
                token_input = result["token_stats"]["total_input_tokens"]
            if "total_all_tokens" in result["token_stats"]:
                token_total = result["token_stats"]["total_all_tokens"]
            else:
                token_total = token_input + token_output
                
            if "total_runtime" in result["token_stats"]:
                runtime_total = result["token_stats"]["total_runtime"]
            if "total_gen_time" in result["token_stats"]:
                gen_time_total = result["token_stats"]["total_gen_time"]
            if "sqlmap_execution_time" in result["token_stats"]:
                sqlmap_exec_time = result["token_stats"]["sqlmap_execution_time"]
        
        output_rate = token_output / gen_time_total if gen_time_total > 0 else 0
        runtime_rate = token_total / runtime_total if runtime_total > 0 else 0
        status = "成功" if result['success'] else "失败"
        
        # 删除sqlmap_exec_time列
        token_markdown += f"| {i+1} | {result['url']} | {token_input:,} | {token_output:,} | {token_total:,} | {gen_time_total:.2f} | {runtime_total:.2f} | {output_rate:.2f} | {runtime_rate:.2f} | {status} |\n"
        
        # 添加到URL详细信息Excel数据
        url_excel_data["序号"].append(i+1)
        url_excel_data["URL"].append(result['url'])
        url_excel_data["输入Token"].append(token_input)
        url_excel_data["输出Token"].append(token_output)
        url_excel_data["总Token"].append(token_total)
        url_excel_data["生成时间(秒)"].append(gen_time_total)
        url_excel_data["运行时间(秒)"].append(runtime_total)
        # 删除sqlmap_exec_time字段
        url_excel_data["输出速率 (tokens/秒)"].append(output_rate)
        url_excel_data["运行Token速率 (tokens/秒)"].append(runtime_rate)
        url_excel_data["成功状态"].append(status)
    
    # 添加每个URL的详细token统计表格
    token_markdown += "\n\n## 每个URL的详细Token统计表格\n\n"
    
    # 确保url_token_tables不为空
    if not url_token_tables:
        token_markdown += "*没有详细的URL Token统计数据*\n\n"
    
    for url_data in url_token_tables:
        index = url_data["index"]
        url = url_data["url"]
        token_data = url_data["token_data"]
        
        token_markdown += f"### URL {index}: {url}\n\n"
        
        # 添加token信息表格
        token_markdown += """| 智能体 | 输入Token | 输出Token | 总Token | 输出速率 (tokens/秒) | 运行Token速率 (tokens/秒) | API调用次数 | 生成时间 (秒) | 运行时间 (秒) | 说明 |
|--------|-----------|-----------|---------|----------------------|---------------------------|-------------|---------------|---------------|------|
"""
        
        # 只包含主要智能体
        main_agents = ["ENVAgent", "VoteAgent", "WAFAgent"]
        display_agents = {
            "ENVAgent": {"name": "感知智能体", "description": "从初始化到参数提取完成"},
            "VoteAgent": {"name": "投票智能体", "description": "从参数排序开始到SQLMap命令生成完成"},
            "WAFAgent": {"name": "WAF智能体", "description": "从WAF分析开始到选择waf脚本"}
        }
        
        # 添加各智能体的数据 - 确保按顺序包含所有三个主要智能体
        total_data = token_data.get("total", {})
        runtime = total_data.get("elapsed_seconds", 0)
        
        for agent_id in main_agents:
            agent_info = display_agents[agent_id]
            display_name = agent_info["name"]
            description = agent_info["description"]
            
            # 如果智能体存在数据，使用它的数据，否则使用零值
            if "agents" in token_data and agent_id in token_data["agents"]:
                data = token_data["agents"][agent_id]
                
                tokens_input = data.get("tokens", {}).get("input", 0)
                tokens_output = data.get("tokens", {}).get("output", 0)
                tokens_total = tokens_input + tokens_output
                calls = data.get("calls", 0)
                gen_time = data.get("generation_seconds", 0)
                agent_runtime = data.get("elapsed_seconds", runtime)
                
                # 计算速率
                output_rate = tokens_output / gen_time if gen_time > 0 else 0
                runtime_rate = tokens_total / agent_runtime if agent_runtime > 0 else 0
            else:
                # 使用零值
                tokens_input = 0
                tokens_output = 0
                tokens_total = 0
                calls = 0
                gen_time = 0.00
                agent_runtime = runtime
                output_rate = 0.00
                runtime_rate = 0.00
            
            token_markdown += f"| {display_name} | {tokens_input:,} | {tokens_output:,} | {tokens_total:,} | {output_rate:.2f} | {runtime_rate:.2f} | {calls} | {gen_time:.2f} | {agent_runtime:.2f} | {description} |\n"
        
        # 添加合计行（如果有）
        if "total" in token_data:
            total_data = token_data["total"]
            
            tokens_input = total_data.get("input", 0)
            tokens_output = total_data.get("output", 0)
            tokens_total = tokens_input + tokens_output
            calls = total_data.get("calls", 0)
            gen_time = total_data.get("generation_seconds", 0)
            runtime = total_data.get("elapsed_seconds", 0)
            
            # 计算总速率
            output_rate = tokens_output / gen_time if gen_time > 0 else 0
            runtime_rate = tokens_total / runtime if runtime > 0 else 0
            
            token_markdown += f"| **合计** | **{tokens_input:,}** | **{tokens_output:,}** | **{tokens_total:,}** | **{output_rate:.2f}** | **{runtime_rate:.2f}** | **{calls}** | **{gen_time:.2f}** | **{runtime:.2f}** | |\n"
    
    # 写入Token统计Markdown报告
    with open(os.path.join(batch_dir, "token_summary.md"), 'w', encoding='utf-8') as f:
        f.write(token_markdown)
    
    # 导出为Excel文件
    excel_file = os.path.join(batch_dir, "token_summary.xlsx")
    try:
        import pandas as pd
        
        # 创建一个Excel writer
        with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
            # 将智能体Token统计转换为DataFrame并写入Excel
            pd.DataFrame(excel_data).to_excel(writer, sheet_name='智能体汇总统计', index=False)
            
            # 将URL详细信息转换为DataFrame并写入Excel
            pd.DataFrame(url_excel_data).to_excel(writer, sheet_name='URL详细统计', index=False)
            
            # 为每个URL添加单独的详细统计表格
            for url_data in url_token_tables:
                index = url_data["index"]
                url_short = url_data["url"].split('/')[-2] if '/' in url_data["url"] else url_data["url"]
                url_short = url_short[:20]  # 限制URL长度避免Excel表名过长
                sheet_name = f'URL{index}_{url_short}'
                
                # 准备数据
                url_token_detail = {
                    "agent": ["智能体"],
                    "tokens_input": ["输入Token"],
                    "tokens_output": ["输出Token"],
                    "tokens_total": ["总Token"],
                    "output_rate": ["输出速率 (tokens/秒)"],
                    "runtime_rate": ["运行Token速率 (tokens/秒)"],
                    "calls": ["API调用次数"],
                    "gen_time": ["生成时间 (秒)"],
                    "runtime": ["运行时间 (秒)"],
                    "description": ["说明"]
                }
                
                token_data = url_data["token_data"]
                total_data = token_data.get("total", {})
                runtime = total_data.get("elapsed_seconds", 0)
                
                # 获取SQLMap执行时间（如果有）
                sqlmap_exec_time = token_data.get("sqlmap_execution_time", 0)
                
                # 只包含主要智能体数据 - 确保按顺序包含所有三个主要智能体
                for agent_id in main_agents:
                    agent_info = display_agents[agent_id]
                    display_name = agent_info["name"]
                    description = agent_info["description"]
                    
                    # 如果智能体存在数据，使用它的数据，否则使用零值
                    if "agents" in token_data and agent_id in token_data["agents"]:
                        data = token_data["agents"][agent_id]
                        
                        tokens_input = data.get("tokens", {}).get("input", 0)
                        tokens_output = data.get("tokens", {}).get("output", 0)
                        tokens_total = tokens_input + tokens_output
                        calls = data.get("calls", 0)
                        gen_time = data.get("generation_seconds", 0)
                        agent_runtime = data.get("elapsed_seconds", runtime)
                        
                        # 计算速率
                        output_rate = tokens_output / gen_time if gen_time > 0 else 0
                        runtime_rate = tokens_total / agent_runtime if agent_runtime > 0 else 0
                    else:
                        # 使用零值
                        tokens_input = 0
                        tokens_output = 0
                        tokens_total = 0
                        calls = 0
                        gen_time = 0.00
                        agent_runtime = runtime
                        output_rate = 0.00
                        runtime_rate = 0.00
                        
                    url_token_detail["agent"].append(display_name)
                    url_token_detail["tokens_input"].append(tokens_input)
                    url_token_detail["tokens_output"].append(tokens_output)
                    url_token_detail["tokens_total"].append(tokens_total)
                    url_token_detail["output_rate"].append(output_rate)
                    url_token_detail["runtime_rate"].append(runtime_rate)
                    url_token_detail["calls"].append(calls)
                    url_token_detail["gen_time"].append(gen_time)
                    url_token_detail["runtime"].append(agent_runtime)
                    url_token_detail["description"].append(description)
                
                # 添加合计行（如果有）
                if "total" in token_data:
                    total_data = token_data["total"]
                    
                    tokens_input = total_data.get("input", 0)
                    tokens_output = total_data.get("output", 0)
                    tokens_total = tokens_input + tokens_output
                    calls = total_data.get("calls", 0)
                    gen_time = total_data.get("generation_seconds", 0)
                    runtime = total_data.get("elapsed_seconds", 0)
                    
                    # 计算总速率
                    output_rate = tokens_output / gen_time if gen_time > 0 else 0
                    runtime_rate = tokens_total / runtime if runtime > 0 else 0
                    
                    url_token_detail["agent"].append("合计")
                    url_token_detail["tokens_input"].append(tokens_input)
                    url_token_detail["tokens_output"].append(tokens_output)
                    url_token_detail["tokens_total"].append(tokens_total)
                    url_token_detail["output_rate"].append(output_rate)
                    url_token_detail["runtime_rate"].append(runtime_rate)
                    url_token_detail["calls"].append(calls)
                    url_token_detail["gen_time"].append(gen_time)
                    url_token_detail["runtime"].append(runtime)
                    url_token_detail["description"].append("")
                
                # 将该URL的详细统计写入Excel
                pd.DataFrame(url_token_detail).to_excel(writer, sheet_name=sheet_name, index=False)
            
        console.print(f"[bold green]Token统计已成功导出到Excel: {excel_file}[/]")
    except ImportError:
        console.print("[yellow]警告: 无法导出Excel文件，缺少pandas库。请安装pandas: pip install pandas[/]")
    except Exception as e:
        console.print(f"[yellow]警告: 导出Excel文件时出错: {str(e)}[/]")
    
    # 显示Token统计表格
    console.print("\n")
    # 删除以下行，避免重复显示表格
    # console.print(token_table)
    
    # 使用一个统一的状态消息，同时显示两个文件的位置
    if os.path.exists(excel_file):
        console.print(f"[bold green]Token统计汇总已保存: [/][green]MD: {os.path.join(batch_dir, 'token_summary.md')}, Excel: {excel_file}[/]")
    else:
        console.print(f"[bold green]Token统计汇总已保存到: {os.path.join(batch_dir, 'token_summary.md')}[/]")
    
    # 在batch_test_urls函数中，更改WAFAgent运行时间收集
    # 直接使用我们从URL结果收集的WAFAgent信息
    waf_runtime_sum = 0
    waf_runtime_count = 0
    
    # 修改WAFAgent运行时间检测 - 直接在结果列表中查找waf_runtime
    for result in results:
        try:
            # 检查result是否有full_output键
            if not isinstance(result, dict):
                continue
                
            # 从结果的全局输出中尝试捕获WAFAgent运行时间模式
            # 使用get方法安全地获取full_output，并提供一个默认值
            full_output = result.get("full_output", "")
            if isinstance(full_output, str) and full_output:
                # 尝试在token表格中找到WAFAgent的行
                lines = full_output.split("\n")
                for line in lines:
                    if "WAFAgent" in line and "|" in line:
                        # 这可能是表格中的WAFAgent行
                        parts = line.split("|")
                        if len(parts) >= 9:  # 确保有足够的列
                            runtime_col = parts[8].strip()
                            # 尝试提取数字
                            import re
                            runtime_match = re.search(r"(\d+\.\d+)", runtime_col)
                            if runtime_match:
                                found_runtime = float(runtime_match.group(1))
                                if found_runtime > 0 and found_runtime > waf_runtime_sum:
                                    waf_runtime_sum = found_runtime
                                    console.print(f"[bold magenta]从表格中捕获WAFAgent运行时间: {waf_runtime_sum:.2f}秒[/]")
                                    break
        except Exception as e:
            console.print(f"[dim]尝试从结果中提取WAFAgent运行时间时出错: {str(e)}[/]")
    
    # 如果有收集到WAFAgent运行时间，强制更新
    if waf_runtime_sum > 0:
        all_token_stats["WAFAgent"]["runtime"] = waf_runtime_sum
        console.print(f"[dim]已更新WAFAgent运行总时间: {waf_runtime_sum:.2f}秒, 来自{waf_runtime_count}个URL[/]")
    
    # 为WAFAgent特殊处理运行Token速率
    if all_token_stats["WAFAgent"]["tokens_total"] > 0:
        waf_runtime = all_token_stats["WAFAgent"]["runtime"]
        waf_tokens = all_token_stats["WAFAgent"]["tokens_total"]
        
        # 确保有有效的运行时间
        if waf_runtime <= 0 and waf_runtime_sum > 0:
            waf_runtime = waf_runtime_sum
            all_token_stats["WAFAgent"]["runtime"] = waf_runtime
        
        # 计算速率
        if waf_runtime > 0:
            runtime_rate = waf_tokens / waf_runtime
            # 检查速率是否在合理范围内
            if runtime_rate > 5000:  # 设置一个合理的上限
                console.print(f"[yellow]警告: WAFAgent运行Token速率异常高: {runtime_rate:.2f}，将其限制在合理范围内[/]")
                runtime_rate = waf_tokens / (waf_tokens / 25)  # 使用一个合理的默认速率25 token/s
            all_token_stats["WAFAgent"]["runtime_rate"] = runtime_rate
        else:
            # 如果没有运行时间，使用全局平均速率
            all_token_stats["WAFAgent"]["runtime_rate"] = 25  # 使用一个合理的默认值
    
    # 初始化WAFAgent的runtime_rate键，确保后续能够安全访问
    if "WAFAgent" in all_token_stats:
        if "runtime_rate" not in all_token_stats["WAFAgent"]:
            all_token_stats["WAFAgent"]["runtime_rate"] = 0
            
        # 确保WAFAgent运行时间被正确设置，如果有收集到实际数据
        if waf_runtime_sum > 0 and all_token_stats["WAFAgent"]["runtime"] == 0:
            all_token_stats["WAFAgent"]["runtime"] = waf_runtime_sum
            console.print(f"[bold cyan]修正WAFAgent运行时间: 0.00 → {waf_runtime_sum:.2f}秒[/]")
            
            # 同时更新总运行时间
            all_token_stats["total"]["runtime"] += waf_runtime_sum
            console.print(f"[bold cyan]更新总运行时间，添加WAFAgent时间: {waf_runtime_sum:.2f}秒[/]")
    
    # 检查是否需要特殊处理WAFAgent统计数据
    if not args.use_waf or urls_using_waf == 0:
        all_token_stats["WAFAgent"] = {
            "tokens_input": 0, 
            "tokens_output": 0, 
            "tokens_total": 0, 
            "calls": 0, 
            "runtime": 0, 
            "gen_time": 0, 
            "output_rate": 0, 
            "runtime_rate": 0
        }
        console.print(f"[bold cyan]批处理统计前: 重置WAFAgent统计数据为0（未使用WAFAgent）[/]")
        
        # 重新计算总token，确保不包含WAFAgent的数据
        all_token_stats["total"]["tokens_input"] = all_token_stats["ENVAgent"]["tokens_input"] + all_token_stats["VoteAgent"]["tokens_input"]
        all_token_stats["total"]["tokens_output"] = all_token_stats["ENVAgent"]["tokens_output"] + all_token_stats["VoteAgent"]["tokens_output"]
        all_token_stats["total"]["tokens_total"] = all_token_stats["total"]["tokens_input"] + all_token_stats["total"]["tokens_output"]
        all_token_stats["total"]["calls"] = all_token_stats["ENVAgent"]["calls"] + all_token_stats["VoteAgent"]["calls"]
        all_token_stats["total"]["gen_time"] = all_token_stats["ENVAgent"]["gen_time"] + all_token_stats["VoteAgent"]["gen_time"]
        console.print(f"[bold cyan]重新计算总计统计，确保不包含WAFAgent数据[/]")
    
    # 计算每个智能体的速率
    for agent, stats in all_token_stats.items():
        # 计算输出速率
        if stats["gen_time"] > 0:
            stats["output_rate"] = stats["tokens_output"] / stats["gen_time"]
        else:
            stats["output_rate"] = 0
        
        # 计算运行Token速率
        if stats["runtime"] > 0:
            stats["runtime_rate"] = stats["tokens_total"] / stats["runtime"]
        else:
            stats["runtime_rate"] = 0
        
        # 限制不合理的速率值
        if stats["runtime_rate"] > 10000:
            stats["runtime_rate"] = 0
            console.print(f"[yellow]警告: 在{agent}的运行Token速率计算中检测到异常值 (>10000)，已重置为0[/]")
            
        console.print(f"[dim]{agent} 统计: 输出速率={stats['output_rate']:.2f}, 运行速率={stats['runtime_rate']:.2f}[/]")
    
    # 修复WAF智能体的运行时间和速率
    if "WAFAgent" in all_token_stats:
        # 确保WAFAgent的运行时间不为0
        if waf_runtime_sum > 0 and all_token_stats["WAFAgent"]["runtime"] == 0:
            all_token_stats["WAFAgent"]["runtime"] = waf_runtime_sum
            console.print(f"[bold green]已修复WAF智能体运行时间: {waf_runtime_sum:.2f}秒[/]")
        
        # 重新计算输出速率
        if all_token_stats["WAFAgent"]["gen_time"] > 0:
            all_token_stats["WAFAgent"]["output_rate"] = all_token_stats["WAFAgent"]["tokens_output"] / all_token_stats["WAFAgent"]["gen_time"]
        
        # 重新计算运行Token速率
        waf_runtime = all_token_stats["WAFAgent"]["runtime"]
        if waf_runtime > 0:
            all_token_stats["WAFAgent"]["runtime_rate"] = all_token_stats["WAFAgent"]["tokens_total"] / waf_runtime
            console.print(f"[dim]WAF智能体运行速率: {all_token_stats['WAFAgent']['runtime_rate']:.2f}[/]")
    
    # 始终重新计算总运行时间，确保包含所有智能体的运行时间
    env_runtime = all_token_stats["ENVAgent"]["runtime"]
    vote_runtime = all_token_stats["VoteAgent"]["runtime"]
    waf_runtime = all_token_stats["WAFAgent"]["runtime"]
    
    # 计算正确的总运行时间，根据是否使用WAFAgent决定是否包含其运行时间
    if not args.use_waf:
        # 不使用WAFAgent，总运行时间不包含WAFAgent时间
        all_token_stats["total"]["runtime"] = env_runtime + vote_runtime
        console.print(f"[bold cyan]总运行时间不包含WAFAgent: {env_runtime:.2f} + {vote_runtime:.2f} = {all_token_stats['total']['runtime']:.2f}秒[/]")
    else:
        # 使用WAFAgent，总运行时间包含WAFAgent时间
        all_token_stats["total"]["runtime"] = env_runtime + vote_runtime + waf_runtime
        console.print(f"[bold cyan]总运行时间包含WAFAgent: {env_runtime:.2f} + {vote_runtime:.2f} + {waf_runtime:.2f} = {all_token_stats['total']['runtime']:.2f}秒[/]")
    
    # 重新计算总运行Token速率
    if all_token_stats["total"]["runtime"] > 0:
        all_token_stats["total"]["runtime_rate"] = all_token_stats["total"]["tokens_total"] / all_token_stats["total"]["runtime"]
        console.print(f"[bold green]已更新总运行时间: {all_token_stats['total']['runtime']:.2f}秒 (ENVAgent: {env_runtime:.2f}秒, VoteAgent: {vote_runtime:.2f}秒, WAFAgent: {waf_runtime:.2f}秒)[/]")
    
    # 修复NameError
    token_summary = {}  # 初始化token_summary变量
    
    # 通过在这里记录token_table的重新创建，解决重复表格的问题
    token_table = None  # 将token_table置为None，防止重复显示
    
    return results

def main():
    """
    主函数，处理命令行参数并启动SQL注入测试
    """
    import argparse
    
    # 创建命令行参数解析器
    parser = argparse.ArgumentParser(description="SQLiPecker - 基于LLM的SQL注入测试工具")
    
    # 为多URL测试创建一个互斥组
    url_group = parser.add_mutually_exclusive_group(required=True)
    url_group.add_argument("--url", type=str, help="要测试的URL")
    url_group.add_argument("--url-file", type=str, help="包含多个URL的文件路径，批量测试")
    
    # 添加cookie参数
    parser.add_argument("--cookie", type=str, help="用于访问需要登录的页面的Cookie字符串")
    
    # 模型选择
    parser.add_argument("--model", type=str, default="deepseek-chat", help="默认模型名称 (默认: deepseek-chat，将同时用于所有模型类型)")
    parser.add_argument("--reasoning-model", type=str, help="用于推理的模型 (可选，默认使用--model)")
    parser.add_argument("--general-model", type=str, help="用于通用任务的模型 (可选，默认使用--model)")
    
    # 日志和输出选项
    parser.add_argument("--log-dir", type=str, default="logs", help="日志目录路径 (默认: logs)")
    parser.add_argument("--batch", action="store_true", help="启用批处理模式，自动执行，无需用户交互")
    parser.add_argument("--use-langfuse", action="store_true", help="启用Langfuse日志记录")
    
    # 高级测试选项
    parser.add_argument("--test-db", choices=["auto", "yes", "no"], default="auto", 
                        help="是否测试数据库 (默认: auto)")
    parser.add_argument("--gen-report", choices=["auto", "yes", "no"], default="auto", 
                        help="是否生成报告 (默认: auto)")
    parser.add_argument("--no-task-tree", action="store_true", help="不显示SQL注入任务树")
    parser.add_argument("--no-vote-agent", action="store_true", help="不使用Vote智能体")
    
    
    # Tamper Agent选项
    parser.add_argument("--use-waf", action="store_true", help="启用Tamper智能体进行WAF绕过")
    
    # 添加测试ID选项，用于与API集成
    parser.add_argument("--test-id", type=str, help="API提供的测试ID，用于保持测试记录一致性")
    
    # 解析命令行参数
    args = parser.parse_args()
    # print(f"Debug - main args: cookie={getattr(args, 'cookie', None)}")
    
    
    # 处理多URL测试模式
    if args.url_file:
        # 批量URL测试模式
        print(f"从文件加载URLs: {args.url_file}")
        batch_test_urls(args.url_file, args)
    else:
        # 单URL测试模式
        url = args.url
        if not (url.startswith("http://") or url.startswith("https://")):
            url = "http://" + url
        
        # 创建并运行SQL注入测试实例
        # 不需要再全局声明args，因为它已经是局部变量
        
        sqli = SQLi(
            url=url,
            log_dir=args.log_dir,
            model=args.model,
            reasoning_model=args.reasoning_model,
            general_model=args.general_model,
            batch=args.batch,
            use_langfuse_logging=args.use_langfuse,
            test_db=args.test_db,
            gen_report=args.gen_report,
            show_task_tree=not args.no_task_tree,
            use_vote_agent=not args.no_vote_agent,
            use_waf=args.use_waf,
            cookie=args.cookie
        )
        
        # 开始测试
        sqli.start_testing()
        
        # 关闭日志记录
        if hasattr(sqli.console, 'close_log'):
            sqli.console.close_log()

if __name__ == "__main__":
    main()
