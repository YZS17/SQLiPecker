#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Precise Token Tracker with Official Pricing

This module provides accurate token tracking and cost calculation
based on official API pricing from various model providers.

Similar to CAI's approach:
1. First try local pricing.json file
2. Then try LiteLLM pricing API
3. Fall back to built-in pricing data

Pricing sources:
- LiteLLM: https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json
- DeepSeek: https://api-docs.deepseek.com/quick_start/pricing
- OpenAI: https://openai.com/api/pricing
- Anthropic: https://www.anthropic.com/pricing
"""

import json
import time
import threading
import pathlib
from datetime import datetime
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field

# Try to import requests for API pricing
try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

# Try to import litellm for cost calculation
try:
    import litellm
    HAS_LITELLM = True
except ImportError:
    HAS_LITELLM = False


# ==================== Active/Idle Time Tracking (CAI Style) ====================
# Global timing variables for tracking active and idle time
_active_timer_start = None
_active_time_total = 0.0
_idle_timer_start = None
_idle_time_total = 0.0
_timing_lock = threading.Lock()


def start_active_timer():
    """
    Start measuring active time (when LLM is processing or tool is executing).
    Pauses the idle timer if it's running.
    """
    global _active_timer_start, _idle_timer_start, _idle_time_total
    
    with _timing_lock:
        # If idle timer is running, pause it and accumulate time
        if _idle_timer_start is not None:
            idle_duration = time.time() - _idle_timer_start
            _idle_time_total += idle_duration
            _idle_timer_start = None
        
        # Start active timer if not already running
        if _active_timer_start is None:
            _active_timer_start = time.time()


def stop_active_timer():
    """
    Stop measuring active time and accumulate the total.
    Restarts the idle timer.
    """
    global _active_timer_start, _active_time_total, _idle_timer_start
    
    with _timing_lock:
        # If active timer is running, pause it and accumulate time
        if _active_timer_start is not None:
            active_duration = time.time() - _active_timer_start
            _active_time_total += active_duration
            _active_timer_start = None
        
        # Start idle timer if not already running
        if _idle_timer_start is None:
            _idle_timer_start = time.time()


def start_idle_timer():
    """
    Start measuring idle time (when waiting for user input).
    Pauses the active timer if it's running.
    """
    global _idle_timer_start, _active_timer_start, _active_time_total
    
    with _timing_lock:
        # If active timer is running, pause it and accumulate time
        if _active_timer_start is not None:
            active_duration = time.time() - _active_timer_start
            _active_time_total += active_duration
            _active_timer_start = None
        
        # Start idle timer if not already running
        if _idle_timer_start is None:
            _idle_timer_start = time.time()


def get_active_time():
    """
    Get the total active time (LLM processing, tool execution).
    Returns a formatted string like "1h 30m 45s" or "45s" or "5m 30s".
    """
    global _active_time_total, _active_timer_start
    
    with _timing_lock:
        # Calculate total active time including current active period if running
        total_active_seconds = _active_time_total
        if _active_timer_start is not None:
            current_active_duration = time.time() - _active_timer_start
            total_active_seconds += current_active_duration
    
    # Format the time string
    hours, remainder = divmod(int(total_active_seconds), 3600)
    minutes, seconds = divmod(remainder, 60)
    
    if hours > 0:
        return f"{hours}h {minutes}m {seconds}s"
    elif minutes > 0:
        return f"{minutes}m {seconds}s"
    else:
        return f"{seconds}s"


def get_idle_time():
    """
    Get the total idle time (waiting for user input).
    Returns a formatted string like "1h 30m 45s" or "45s" or "5m 30s".
    """
    global _idle_time_total, _idle_timer_start
    
    with _timing_lock:
        # Calculate total idle time including current idle period if running
        total_idle_seconds = _idle_time_total
        if _idle_timer_start is not None:
            current_idle_duration = time.time() - _idle_timer_start
            total_idle_seconds += current_idle_duration
    
    # Format the time string
    hours, remainder = divmod(int(total_idle_seconds), 3600)
    minutes, seconds = divmod(remainder, 60)
    
    if hours > 0:
        return f"{hours}h {minutes}m {seconds}s"
    elif minutes > 0:
        return f"{minutes}m {seconds}s"
    else:
        return f"{seconds}s"


def get_active_time_seconds():
    """Get the total active time in seconds for precise measurement."""
    global _active_time_total, _active_timer_start
    
    with _timing_lock:
        total_active_seconds = _active_time_total
        if _active_timer_start is not None:
            current_active_duration = time.time() - _active_timer_start
            total_active_seconds += current_active_duration
    
    return total_active_seconds


def get_idle_time_seconds():
    """Get the total idle time in seconds for precise measurement."""
    global _idle_time_total, _idle_timer_start
    
    with _timing_lock:
        total_idle_seconds = _idle_time_total
        if _idle_timer_start is not None:
            current_idle_duration = time.time() - _idle_timer_start
            total_idle_seconds += current_idle_duration
    
    return total_idle_seconds


def reset_timers():
    """Reset all timing counters."""
    global _active_timer_start, _active_time_total, _idle_timer_start, _idle_time_total
    
    with _timing_lock:
        _active_timer_start = None
        _active_time_total = 0.0
        _idle_timer_start = None
        _idle_time_total = 0.0


# Initialize idle timer at module load - system starts in idle state
start_idle_timer()


# ==================== Built-in Pricing (USD per token) ====================
# These are fallback values when local/remote pricing is unavailable
# Note: prices are per TOKEN, not per million tokens

BUILTIN_PRICING = {
    # DeepSeek Models
    "deepseek-chat": {
        "input_cost_per_token": 0.56 / 1_000_000,  # $0.56 per 1M tokens
        "output_cost_per_token": 1.68 / 1_000_000,  # $1.68 per 1M tokens
        "cache_read_input_token_cost": 0.07 / 1_000_000,
        "litellm_provider": "deepseek",
    },
    "deepseek-reasoner": {
        "input_cost_per_token": 0.56 / 1_000_000,
        "output_cost_per_token": 1.68 / 1_000_000,
        "cache_read_input_token_cost": 0.07 / 1_000_000,
        "litellm_provider": "deepseek",
    },
    
    # OpenAI Models
    "gpt-4o": {
        "input_cost_per_token": 2.50 / 1_000_000,
        "output_cost_per_token": 10.00 / 1_000_000,
        "cache_read_input_token_cost": 1.25 / 1_000_000,
        "litellm_provider": "openai",
    },
    "gpt-4o-mini": {
        "input_cost_per_token": 0.15 / 1_000_000,
        "output_cost_per_token": 0.60 / 1_000_000,
        "cache_read_input_token_cost": 0.075 / 1_000_000,
        "litellm_provider": "openai",
    },
    "gpt-4-turbo": {
        "input_cost_per_token": 10.00 / 1_000_000,
        "output_cost_per_token": 30.00 / 1_000_000,
        "litellm_provider": "openai",
    },
    "gpt-4": {
        "input_cost_per_token": 30.00 / 1_000_000,
        "output_cost_per_token": 60.00 / 1_000_000,
        "litellm_provider": "openai",
    },
    "gpt-3.5-turbo": {
        "input_cost_per_token": 0.50 / 1_000_000,
        "output_cost_per_token": 1.50 / 1_000_000,
        "litellm_provider": "openai",
    },
    "o1-preview": {
        "input_cost_per_token": 15.00 / 1_000_000,
        "output_cost_per_token": 60.00 / 1_000_000,
        "litellm_provider": "openai",
    },
    "o1-mini": {
        "input_cost_per_token": 3.00 / 1_000_000,
        "output_cost_per_token": 12.00 / 1_000_000,
        "litellm_provider": "openai",
    },
    
    # Anthropic Models
    "claude-3-5-sonnet-20241022": {
        "input_cost_per_token": 3.00 / 1_000_000,
        "output_cost_per_token": 15.00 / 1_000_000,
        "cache_read_input_token_cost": 1.50 / 1_000_000,
        "litellm_provider": "anthropic",
    },
    "claude-3-5-haiku-20241022": {
        "input_cost_per_token": 0.80 / 1_000_000,
        "output_cost_per_token": 4.00 / 1_000_000,
        "cache_read_input_token_cost": 0.40 / 1_000_000,
        "litellm_provider": "anthropic",
    },
    "claude-3-opus-20240229": {
        "input_cost_per_token": 15.00 / 1_000_000,
        "output_cost_per_token": 75.00 / 1_000_000,
        "cache_read_input_token_cost": 7.50 / 1_000_000,
        "litellm_provider": "anthropic",
    },
    "claude-3-sonnet-20240229": {
        "input_cost_per_token": 3.00 / 1_000_000,
        "output_cost_per_token": 15.00 / 1_000_000,
        "litellm_provider": "anthropic",
    },
    "claude-3-haiku-20240307": {
        "input_cost_per_token": 0.25 / 1_000_000,
        "output_cost_per_token": 1.25 / 1_000_000,
        "cache_read_input_token_cost": 0.125 / 1_000_000,
        "litellm_provider": "anthropic",
    },
    
    # Google Models
    "gemini-2.0-flash": {
        "input_cost_per_token": 0.10 / 1_000_000,
        "output_cost_per_token": 0.40 / 1_000_000,
        "litellm_provider": "gemini",
    },
    "gemini-1.5-pro": {
        "input_cost_per_token": 3.50 / 1_000_000,
        "output_cost_per_token": 10.50 / 1_000_000,
        "litellm_provider": "gemini",
    },
    "gemini-1.5-flash": {
        "input_cost_per_token": 0.075 / 1_000_000,
        "output_cost_per_token": 0.30 / 1_000_000,
        "litellm_provider": "gemini",
    },
    "gemini-pro": {
        "input_cost_per_token": 0.50 / 1_000_000,
        "output_cost_per_token": 1.50 / 1_000_000,
        "litellm_provider": "gemini",
    },
}


@dataclass
class UsageRecord:
    """Single usage record for an API call."""
    timestamp: float
    agent: str
    model: str
    input_tokens: int
    output_tokens: int
    cache_hit: bool
    input_cost: float
    output_cost: float
    total_cost: float
    generation_time: Optional[float] = None
    
    def to_dict(self) -> Dict:
        return {
            "timestamp": self.timestamp,
            "agent": self.agent,
            "model": self.model,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cache_hit": self.cache_hit,
            "input_cost": self.input_cost,
            "output_cost": self.output_cost,
            "total_cost": self.total_cost,
            "generation_time": self.generation_time
        }


class PreciseTokenTracker:
    """
    Precise token tracker with official pricing calculation.
    
    Similar to CAI's CostTracker:
    1. First try local pricing.json file
    2. Then try LiteLLM pricing API
    3. Fall back to built-in pricing
    4. Use litellm.completion_cost if available
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self.session_start = time.time()
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Pricing cache
        self.pricing_cache: Dict[str, Dict] = {}
        self._remote_pricing_loaded = False
        self._remote_pricing_data: Dict = {}
        
        # Usage records
        self.records: List[UsageRecord] = []
        
        # Aggregated stats
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost = 0.0
        self.total_api_calls = 0
        
        # Per-agent stats
        self.agent_stats: Dict[str, Dict] = {}
        
        # Per-model stats
        self.model_stats: Dict[str, Dict] = {}
        
        # Cache hit rate tracking
        self.cache_hits = 0
        self.cache_misses = 0
    
    def _load_local_pricing(self) -> Dict:
        """Load pricing from local pricing.json file."""
        try:
            pricing_path = pathlib.Path("pricing.json")
            if pricing_path.exists():
                with open(pricing_path, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {}
    
    def _load_remote_pricing(self) -> Dict:
        """Load pricing from LiteLLM GitHub repository."""
        if not HAS_REQUESTS:
            return {}
        
        if self._remote_pricing_loaded:
            return self._remote_pricing_data
        
        LITELLM_URL = (
            "https://raw.githubusercontent.com/BerriAI/litellm/main/"
            "model_prices_and_context_window.json"
        )
        
        try:
            response = requests.get(LITELLM_URL, timeout=3)
            if response.status_code == 200:
                self._remote_pricing_data = response.json()
                self._remote_pricing_loaded = True
                return self._remote_pricing_data
        except Exception:
            pass
        
        return {}
    
    def get_model_pricing(self, model: str) -> Dict:
        """
        Get pricing for a model using CAI's approach:
        1. Local pricing.json (highest priority)
        2. LiteLLM remote pricing
        3. Built-in pricing
        """
        # Normalize model name
        model_name = model.lower().strip()
        
        # Check cache
        if model_name in self.pricing_cache:
            return self.pricing_cache[model_name]
        
        pricing_info = None
        
        # 1. Try local pricing.json
        local_pricing = self._load_local_pricing()
        if model_name in local_pricing:
            pricing_info = local_pricing[model_name]
        else:
            # Try partial match for local
            for key, info in local_pricing.items():
                if key.lower() in model_name or model_name in key.lower():
                    pricing_info = info
                    break
        
        # 2. Try LiteLLM remote pricing
        if pricing_info is None:
            remote_pricing = self._load_remote_pricing()
            if model_name in remote_pricing:
                pricing_info = remote_pricing[model_name]
            else:
                # Try partial match
                for key, info in remote_pricing.items():
                    if key.lower() in model_name or model_name in key.lower():
                        pricing_info = info
                        break
        
        # 3. Fall back to built-in pricing
        if pricing_info is None:
            if model_name in BUILTIN_PRICING:
                pricing_info = BUILTIN_PRICING[model_name]
            else:
                # Try partial match
                for key, info in BUILTIN_PRICING.items():
                    if key in model_name or model_name in key:
                        pricing_info = info
                        break
        
        # Default to free (local/unknown models)
        if pricing_info is None:
            pricing_info = {
                "input_cost_per_token": 0.0,
                "output_cost_per_token": 0.0,
            }
        
        # Cache and return
        self.pricing_cache[model_name] = pricing_info
        return pricing_info
    
    def calculate_cost(self, 
                       model: str, 
                       input_tokens: int, 
                       output_tokens: int,
                       cache_hit: bool = False) -> Dict[str, float]:
        """
        Calculate the cost for a token usage.
        
        Uses litellm.completion_cost if available, otherwise uses pricing data.
        """
        model_name = model.lower().strip()
        
        # Try litellm first
        if HAS_LITELLM:
            try:
                mock_response = {
                    "model": model_name,
                    "usage": {
                        "prompt_tokens": input_tokens,
                        "completion_tokens": output_tokens,
                        "total_tokens": input_tokens + output_tokens
                    }
                }
                cost = litellm.completion_cost(completion_response=mock_response)
                if cost > 0:
                    return {
                        "input_cost": cost * (input_tokens / (input_tokens + output_tokens)) if (input_tokens + output_tokens) > 0 else 0,
                        "output_cost": cost * (output_tokens / (input_tokens + output_tokens)) if (input_tokens + output_tokens) > 0 else 0,
                        "total_cost": cost,
                        "source": "litellm"
                    }
            except Exception:
                pass
        
        # Fall back to pricing data
        pricing = self.get_model_pricing(model_name)
        
        # Get input cost (with cache pricing if applicable)
        if cache_hit and "cache_read_input_token_cost" in pricing:
            input_cost_per_token = pricing["cache_read_input_token_cost"]
        else:
            input_cost_per_token = pricing.get("input_cost_per_token", 0)
        
        output_cost_per_token = pricing.get("output_cost_per_token", 0)
        
        input_cost = input_tokens * input_cost_per_token
        output_cost = output_tokens * output_cost_per_token
        total_cost = input_cost + output_cost
        
        return {
            "input_cost": input_cost,
            "output_cost": output_cost,
            "total_cost": total_cost,
            "input_rate_per_million": input_cost_per_token * 1_000_000,
            "output_rate_per_million": output_cost_per_token * 1_000_000,
            "source": "pricing_data"
        }
    
    def record_usage(self,
                     agent: str,
                     model: str,
                     input_tokens: int,
                     output_tokens: int,
                     cache_hit: bool = False,
                     generation_time: float = None) -> UsageRecord:
        """
        Record a token usage event with exact tokens from API response.
        """
        costs = self.calculate_cost(model, input_tokens, output_tokens, cache_hit)
        
        record = UsageRecord(
            timestamp=time.time(),
            agent=agent,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_hit=cache_hit,
            input_cost=costs["input_cost"],
            output_cost=costs["output_cost"],
            total_cost=costs["total_cost"],
            generation_time=generation_time
        )
        
        # Store record
        self.records.append(record)
        
        # Update totals
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.total_cost += costs["total_cost"]
        self.total_api_calls += 1
        
        # Update cache stats
        if cache_hit:
            self.cache_hits += 1
        else:
            self.cache_misses += 1
        
        # Update agent stats
        if agent not in self.agent_stats:
            self.agent_stats[agent] = {
                "input_tokens": 0,
                "output_tokens": 0,
                "cost": 0.0,
                "calls": 0,
                "models_used": set()
            }
        
        self.agent_stats[agent]["input_tokens"] += input_tokens
        self.agent_stats[agent]["output_tokens"] += output_tokens
        self.agent_stats[agent]["cost"] += costs["total_cost"]
        self.agent_stats[agent]["calls"] += 1
        self.agent_stats[agent]["models_used"].add(model)
        
        # Update model stats
        if model not in self.model_stats:
            self.model_stats[model] = {
                "input_tokens": 0,
                "output_tokens": 0,
                "cost": 0.0,
                "calls": 0
            }
        
        self.model_stats[model]["input_tokens"] += input_tokens
        self.model_stats[model]["output_tokens"] += output_tokens
        self.model_stats[model]["cost"] += costs["total_cost"]
        self.model_stats[model]["calls"] += 1
        
        return record
    
    def get_session_duration(self) -> float:
        """Get session duration in seconds."""
        return time.time() - self.session_start
    
    def get_cache_hit_rate(self) -> float:
        """Get cache hit rate as percentage."""
        total = self.cache_hits + self.cache_misses
        if total == 0:
            return 0.0
        return (self.cache_hits / total) * 100
    
    def get_summary(self) -> Dict[str, Any]:
        """Get comprehensive usage summary."""
        return {
            "session_id": self.session_id,
            "duration_seconds": self.get_session_duration(),
            "active_time_seconds": get_active_time_seconds(),
            "idle_time_seconds": get_idle_time_seconds(),
            "total": {
                "input_tokens": self.total_input_tokens,
                "output_tokens": self.total_output_tokens,
                "total_tokens": self.total_input_tokens + self.total_output_tokens,
                "cost_usd": self.total_cost,
                "api_calls": self.total_api_calls
            },
            "cache": {
                "hits": self.cache_hits,
                "misses": self.cache_misses,
                "hit_rate_percent": self.get_cache_hit_rate()
            },
            "by_agent": {
                agent: {
                    **stats,
                    "models_used": list(stats["models_used"])
                }
                for agent, stats in self.agent_stats.items()
            },
            "by_model": self.model_stats.copy()
        }
    
    def format_cost(self, cost: float) -> str:
        """Format cost for display."""
        if cost < 0.01:
            return f"${cost:.6f}"
        elif cost < 1:
            return f"${cost:.4f}"
        else:
            return f"${cost:.2f}"
    
    def format_display_summary(self, show_active_time: bool = True) -> str:
        """Format a one-line summary for display."""
        duration = self.get_session_duration()
        active_time = get_active_time_seconds()
        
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
        
        # Format active time
        if show_active_time:
            active_str = get_active_time()
            time_str = f"⏱ {duration_str} (active: {active_str})"
        else:
            time_str = f"⏱ {duration_str}"
        
        total_tokens = self.total_input_tokens + self.total_output_tokens
        if total_tokens >= 1_000_000:
            tokens_str = f"{total_tokens/1_000_000:.2f}M"
        elif total_tokens >= 1000:
            tokens_str = f"{total_tokens/1000:.1f}k"
        else:
            tokens_str = str(total_tokens)
        
        return (
            f"{time_str} | "
            f"📊 {tokens_str} tokens ({self.total_input_tokens:,} in / {self.total_output_tokens:,} out) | "
            f"💰 {self.format_cost(self.total_cost)} | "
            f"🔄 {self.total_api_calls} calls"
        )
    
    def reset(self):
        """Reset all tracking for a new session."""
        self.session_start = time.time()
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.records.clear()
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost = 0.0
        self.total_api_calls = 0
        self.agent_stats.clear()
        self.model_stats.clear()
        self.cache_hits = 0
        self.cache_misses = 0
    
    def save_to_file(self, filepath: pathlib.Path = None):
        """Save usage data to JSON file."""
        if filepath is None:
            filepath = pathlib.Path.home() / ".sqlipecker" / "usage_history.json"
        
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        data = {
            **self.get_summary(),
            "records": [r.to_dict() for r in self.records]
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


# Global instance
GLOBAL_TRACKER = PreciseTokenTracker()


def get_tracker() -> PreciseTokenTracker:
    """Get the global token tracker instance."""
    return GLOBAL_TRACKER


def record_usage(agent: str, model: str, input_tokens: int, output_tokens: int,
                 cache_hit: bool = False, generation_time: float = None) -> UsageRecord:
    """Convenience function to record usage."""
    return GLOBAL_TRACKER.record_usage(
        agent, model, input_tokens, output_tokens, cache_hit, generation_time
    )


def get_model_pricing(model: str) -> Dict:
    """Convenience function to get model pricing."""
    return GLOBAL_TRACKER.get_model_pricing(model)


def calculate_cost(model: str, input_tokens: int, output_tokens: int, 
                   cache_hit: bool = False) -> Dict[str, float]:
    """Convenience function to calculate cost."""
    return GLOBAL_TRACKER.calculate_cost(model, input_tokens, output_tokens, cache_hit)
