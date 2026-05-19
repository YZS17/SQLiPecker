#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
SQLiPecker Interactive REPL Entry Point

Usage:
    python sqli_repl.py
    python sqli_repl.py --model gpt-4o
    python sqli_repl.py --use-waf
"""

import sys
import os
import signal

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def handle_exit(signum=None, frame=None):
    """Graceful exit handler."""
    try:
        from rich.console import Console
        Console().print("\n[green]Goodbye! 👋[/]")
    except:
        print("\nGoodbye!")
    sys.exit(0)


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="SQLiPecker Interactive REPL - SQL Injection Testing CLI"
    )
    
    # Model selection
    parser.add_argument("--model", type=str, default="deepseek-chat", 
                        help="Default model name (default: deepseek-chat)")
    parser.add_argument("--reasoning-model", type=str, 
                        help="Model for reasoning (optional, uses --model)")
    parser.add_argument("--general-model", type=str, 
                        help="Model for general tasks (optional, uses --model)")
    
    # Logging options
    parser.add_argument("--log-dir", type=str, default="logs", 
                        help="Log directory path (default: logs)")
    
    # Feature toggles
    parser.add_argument("--use-waf", action="store_true", 
                        help="Enable WAF bypass agent")
    parser.add_argument("--no-vote-agent", action="store_true", 
                        help="Disable vote agent")
    parser.add_argument("--no-task-tree", action="store_true", 
                        help="Disable task tree visualization")
    
    # Preset URL
    parser.add_argument("--url", type=str, 
                        help="Preset target URL")
    
    args = parser.parse_args()
    
    # Set up signal handlers for graceful exit
    signal.signal(signal.SIGINT, handle_exit)
    try:
        signal.signal(signal.SIGTERM, handle_exit)
    except:
        pass  # SIGTERM may not exist on Windows
    
    # Import and run REPL
    try:
        from repl.core import SQLiPeckerREPL
        
        # Create REPL instance
        repl = SQLiPeckerREPL(
            log_dir=args.log_dir,
            model=args.model,
            reasoning_model=args.reasoning_model or args.model,
            general_model=args.general_model or args.model,
            batch=False,
            use_waf=args.use_waf,
            use_vote_agent=not args.no_vote_agent,
            show_task_tree=not args.no_task_tree
        )
        
        # Set preset URL
        if args.url:
            url = args.url
            if not url.startswith('http'):
                url = 'http://' + url
            repl.current_url = url
        
        # Run REPL
        repl.run()
        
    except ImportError as e:
        print(f"Error: Cannot import required modules: {e}")
        print("\nPlease ensure dependencies are installed:")
        print("  pip install prompt_toolkit rich")
        sys.exit(1)
    except KeyboardInterrupt:
        handle_exit()
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
