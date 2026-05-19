import time
from typing import Dict, List, Tuple, Optional, Any
from rich.console import Console

# Global model name - will be set by the agent
_current_model = "deepseek-chat"


def set_current_model(model: str):
    """Set the current model name for global tracking."""
    global _current_model
    _current_model = model


def get_current_model() -> str:
    """Get the current model name."""
    return _current_model


class TokenTracker:
    """
    Utility class to track token usage across different agents.
    Also syncs with the global PreciseTokenTracker for REPL display.
    """
    def __init__(self, agent_name: str, console: Optional[Console] = None):
        self.agent_name = agent_name
        self.console = console
        self.token_counts = {
            "input": 0,
            "output": 0,
            "total": 0
        }
        self.api_calls = 0
        self.start_time = time.time()
        self.last_call_time = 0
        self.last_call_tokens = 0
        
        # Track actual model generation times
        self.generation_times = []
        self.total_generation_time = 0
        
    def record_usage(self, input_tokens: int, output_tokens: int, generation_time: float = None) -> Dict[str, Any]:
        """
        Record token usage from an API call
        
        Args:
            input_tokens: Number of input tokens used
            output_tokens: Number of output tokens used
            generation_time: Actual model generation time in seconds
            
        Returns:
            Dict with updated token statistics
        """
        # Update token counts
        self.token_counts["input"] += input_tokens
        self.token_counts["output"] += output_tokens
        self.token_counts["total"] += (input_tokens + output_tokens)
        
        # Update call stats
        self.api_calls += 1
        current_time = time.time()
        self.last_call_time = current_time
        self.last_call_tokens = input_tokens + output_tokens
        
        # Record generation time statistics
        if generation_time is not None:
            self.generation_times.append(generation_time)
            self.total_generation_time += generation_time
        
        # Derive rate based on output tokens and generation time when available
        if self.total_generation_time > 0:
            output_token_rate = self.token_counts["output"] / self.total_generation_time
        else:
            # Fall back to elapsed time if generation time is missing
            elapsed = current_time - self.start_time
            output_token_rate = self.token_counts["output"] / elapsed if elapsed > 0 else 0
        
        # Return current stats
        stats = {
            "agent": self.agent_name,
            "tokens": {
                "input": input_tokens,
                "output": output_tokens,
                "total": input_tokens + output_tokens
            },
            "cumulative": self.token_counts.copy(),
            "calls": self.api_calls,
            "rate": output_token_rate,
            "generation_time": generation_time if generation_time is not None else 0
        }
        
        # Log the information if a console is provided
        if self.console:
            self.console.print(
                f"[dim][Token Usage] {self.agent_name}: +{input_tokens + output_tokens} tokens "
                f"(In: {input_tokens}, Out: {output_tokens}) | "
                f"Total: {self.token_counts['total']} | "
                f"Output Rate: {output_token_rate:.2f} tokens/sec[/dim]"
            )
        
        # Sync with GLOBAL_TRACKER for REPL display
        try:
            from repl.cost_tracker import GLOBAL_TRACKER
            GLOBAL_TRACKER.record_usage(
                agent=self.agent_name,
                model=get_current_model(),
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cache_hit=False,
                generation_time=generation_time
            )
        except ImportError:
            pass  # GLOBAL_TRACKER not available
            
        return stats
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get current token usage statistics
        
        Returns:
            Dict with token statistics
        """
        elapsed = time.time() - self.start_time
        
        # Compute rate using output tokens and generation time when possible
        if self.total_generation_time > 0:
            output_token_rate = self.token_counts["output"] / self.total_generation_time
        else:
            # Otherwise compute based on total elapsed time
            output_token_rate = self.token_counts["output"] / elapsed if elapsed > 0 else 0
        
        return {
            "agent": self.agent_name,
            "tokens": self.token_counts.copy(),
            "calls": self.api_calls,
            "elapsed_seconds": elapsed,
            "generation_seconds": self.total_generation_time,
            "rate": output_token_rate
        }
    
    def reset(self):
        """Reset all token tracking statistics"""
        self.token_counts = {
            "input": 0, 
            "output": 0,
            "total": 0
        }
        self.api_calls = 0
        self.start_time = time.time()
        self.last_call_time = 0
        self.last_call_tokens = 0
        
        # Reset generation time statistics
        self.generation_times = []
        self.total_generation_time = 0


def estimate_tokens(text: str) -> int:
    """
    Estimate token count from text (rough approximation)
    
    Args:
        text: Input text to estimate
        
    Returns:
        Estimated token count
    """
    # Simple word-based estimation (not perfect but avoids dependencies)
    if not text:
        return 0
    return len(text.split()) * 4 // 3  # ~4/3 tokens per word on average 


class GlobalTokenTracker:
    """
    Global token tracker that aggregates usage across agents.
    """
    def __init__(self):
        self.agent_trackers = {}
        self.registered_agents = set()
        
    def register_agent_tracker(self, agent_name: str, tracker: TokenTracker):
        """
        Register a token tracker for the given agent.
        
        Args:
            agent_name: Name of the agent
            tracker: TokenTracker instance
        """
        self.agent_trackers[agent_name] = tracker
        self.registered_agents.add(agent_name)
        print(f"Registered token tracker for {agent_name}")
        
    def get_agent_stats(self, agent_name: str) -> Dict[str, Any]:
        """
        Retrieve token statistics for a specific agent.
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            Dict with token statistics
        """
        if agent_name in self.agent_trackers:
            return self.agent_trackers[agent_name].get_stats()
        return None
        
    def get_all_stats(self) -> Dict[str, Any]:
        """
        Retrieve token statistics for all registered agents.
        
        Returns:
            Dict with token statistics for all agents
        """
        result = {}
        for agent_name, tracker in self.agent_trackers.items():
            result[agent_name] = tracker.get_stats()
        return result
        
    def should_track_for_agent(self, owner: str) -> bool:
        """
        Determine whether token usage should be recorded for the agent.
        
        Args:
            owner: Agent name
            
        Returns:
            True if tracking should occur, False otherwise
        """
        # Only track when the owner is a registered agent
        return owner in self.registered_agents


# Instantiate global tracker
global_token_tracker = GlobalTokenTracker() 