from utils.spinner import Spinner
from utils.APIs.model_manager import get_model
from prompts.prompt_class import SQLtestPrompt
from prompts.detector_prompt_class import DetectorPrompt
from tasks.extract_sqlmap_instruction import Extract_Instruction, get_list
from utils.result_determination import result_determination
from utils.prompt_select import prompt_select, prompt_ask
from utils.task_handler import main_task_entry, mainTaskCompleter
from utils.sqli_task_tree import NodeStatus, NodeType
from tasks.test_os_execution import os_execution

from rich.console import Console
from rich.text import Text
from contextlib import nullcontext
from collections import Counter
import loguru
import time, os, re, uuid
import json
import random
import numpy as np
from typing import Dict, List, Tuple, Optional, Any, Union
from utils.token_tracker import TokenTracker, estimate_tokens, global_token_tracker
import uuid

logger = loguru.logger

# ---------------------------------------------------------------------------
# Parameter-ranking mode switch.
#   borda  (default) : historical behaviour, byte-for-byte unchanged
#   shadow           : run Algorithm 1 as well, log it, but execute the borda order
#   algo1            : execute the variance-gated Algorithm 1 order
# ---------------------------------------------------------------------------
RANKING_MODE = os.getenv("SQLIPECKER_RANKING", "borda").strip().lower()
VARIANCE_THETA = float(os.getenv("SQLIPECKER_VARIANCE_THETA", "5.0"))
NUM_VOTES = max(1, int(os.getenv("SQLIPECKER_VOTES", "3")))
RANKING_DUMP = os.getenv("SQLIPECKER_RANKING_DUMP", "1") not in ("0", "false", "False")


class VotingHelper:
    """
    Voting helper class that provides cross-module shared voting functionality
    
    This class is used to solve the problem of duplicate voting logic in SQL testing, allowing different modules to share voting implementation.
    """
    
    @staticmethod
    def get_voted_response(model, prompt, console, num_votes=3, max_retries=1, disable_progress=False, extract_func=None):
        """
        Get majority voting result from model
        
        Args:
            model: LLM model instance
            prompt: Prompt text
            console: Rich console instance
            num_votes: Number of votes
            max_retries: Number of retries
            disable_progress: Whether to disable progress display
            extract_func: Extraction function (optional)
            
        Returns:
            Best response selected by voting
        """
        # Create a temporary VoteAgent instance
        vote_agent = VoteAgent()
        vote_agent.model = model
        vote_agent.console = console
        
        # Directly reuse VoteAgent.get_voted_sqlmap_response
        return vote_agent.get_voted_sqlmap_response(
                prompt, 
                num_votes=num_votes, 
                max_retries=max_retries,
                disable_progress=disable_progress
            )
    
    # Keep basic voting method for emergency use
    @staticmethod
    def _basic_voted_response(model, prompt, console, num_votes=3, max_retries=1, disable_progress=False):
        """Basic voting implementation, used when enhanced version cannot be imported"""
        import random
        import re
        from contextlib import nullcontext
        from collections import Counter
        
        responses = []
        retries = 0
        
        # Create progress context
        progress_ctx = nullcontext() if disable_progress else \
            console.status("[bold cyan]Voting in progress...[/]", spinner="dots")
        
        with progress_ctx as status:
            while retries < max_retries:
                current_round_responses = []
                
                # Get responses for this round
                for i in range(num_votes):
                    try:
                        if not disable_progress:
                            console.print(f"[bold]🔄 Getting response {i+1}/{num_votes}...[/]")
                        
                        result = model.send_new_message(prompt)
                        response = result[0] if isinstance(result, tuple) else result
                        
                        if response and len(response.strip()) > 10:
                            current_round_responses.append(response.strip())
                            
                    except Exception as e:
                        logger.error(f"Failed to get response: {str(e)}")
                        continue
                
                # If no valid responses, retry
                if not current_round_responses:
                    retries += 1
                    time.sleep(1)
                    continue
                    
                responses.extend(current_round_responses)
                
                # Simple counting to select best response
                if responses:
                    # Use simplified text normalization as key
                    normalized_responses = [re.sub(r'\s+', ' ', r.lower().strip()) for r in responses]
                    counts = Counter(normalized_responses)
                    most_common = counts.most_common(1)[0][0]
                    
                    # Find original response
                    for resp in responses:
                        if re.sub(r'\s+', ' ', resp.lower().strip()) == most_common:
                            return resp
                    
                    # If not found, return first response
                    return responses[0]
                
                retries += 1
            
            # All retries failed, return first response or empty string
            return responses[0] if responses else ""


class VoteAgent:
    """
    Vote parameter sorting and Vote SQLMap command generation and validation agent
    
    Main functions:
    1. Sort initial parameters by priority
    2. Generate SQLMap commands
    3. Validate SQLMap command effectiveness
    4. Execute commands and analyze results
    """
    def __init__(self, 
                url="",
                log_dir="logs",
                reasoning_model='',
                general_model='',
                model='',
                batch=False,
                use_langfuse_logging=False,
                test_db='auto',
                gen_report='auto',
                show_task_tree=True,
                use_waf=False,
                cookie=None):
        """
        Initialize voting agent
        
        Args:
            url: Test URL
            log_dir: Log directory
            reasoning_model: Reasoning model name
            general_model: General model name 
            model: Model name
            batch: Whether batch mode
            use_langfuse_logging: Whether to use langfuse logging
            test_db: Whether to test database (auto/yes/no)
            gen_report: Whether to generate report (auto/yes/no)
            show_task_tree: Whether to show SQL injection task tree
            use_waf: Whether to enable Tamper agent for WAF bypass
            cookie: User-specified cookie string
        """
        # Store basic configuration parameters
        self.test_url = url
        self.log_dir = log_dir
        self.batch = batch
        self.test_db = test_db
        self.gen_report = gen_report
        self.show_task_tree = show_task_tree
        self.use_waf = use_waf
        self.cookie = cookie  # Add cookie field
        
        # Initialize console object - must be before token_tracker initialization
        self.console = Console()
        
        # Prompt templates
        self.prompts = SQLtestPrompt
        self.prompts_detector = DetectorPrompt
        
        # Initialize token tracker
        self.token_tracker = TokenTracker("VoteAgent", self.console)
        
        # Set key dependencies
        self.reasoning_model_name = reasoning_model
        self.general_model_name = general_model
        self.model_name = model
        self.model = get_model(reasoning_model, self.log_dir, use_langfuse_logging=use_langfuse_logging)
        
        # If general_model and reasoning_model are the same, reuse instance directly
        if general_model == reasoning_model:
            self.general_model = self.model
        else:
            self.general_model = get_model(general_model, self.log_dir, use_langfuse_logging=use_langfuse_logging)
        
        # Set up token tracking after model initialization
        self._setup_token_tracking()
        
        # EnhancedVote integration attributes
        self.enhanced_vote = None
        self.confidence_threshold = 0.6  # Voting confidence threshold
        
        # Session IDs and method
        self.extract_session_id = None
        self.reasoning_session_id = None
        self.general_session_id = None
        self.Method = None
        self.success_flag = 0
        
        # Conversation history
        self.history = {
            "user": [],
            "reasoning": [],
            "Extract_info": [],
            "sqlmap_output":[],
            "detector":[],
            "exception": [],
        }
        
        # Injection results and voting history
        self.injection_results = {}
        self.vote_history = []
        self.voting_history = []  # Voting history
        self.success_count = 0
        self.failure_count = 0
        self.total_votes = 0
        self.adjusted_votes = 0
        self.confidence_sum = 0
        self.vote_timestamps = []
        self.param_weights = {}  # Parameter weight dictionary
        self.success_rate = 0.5  # Initial success rate assumed to be 50%
        self.anomaly_threshold = 0.8  # Anomaly detection threshold
        
        self.is_completed = False
        self.end_time = None
        self.start_time = None  # Initialize to None, will be set in start_timing
        self.total_runtime = 0  # Cumulative runtime for multiple call scenarios
    
    def start_timing(self):
        """Explicitly start VoteAgent timing, allowing manual start when needed"""
        import time
        import datetime
        if not self.start_time:  # Avoid duplicate start
            self.start_time = time.time()
            self.console.print(f"[bold cyan]🗳️ VoteAgent started at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/]")
        return self.start_time
        
    def reset_timing(self):
        """Reset timer for multiple call scenarios"""
        # If there was an incomplete timing before, add it to total runtime
        if self.start_time and not self.is_completed:
            current_time = time.time()
            elapsed = current_time - self.start_time
            self.total_runtime += elapsed
            self.console.print(f"[bold yellow]⚠️ VoteAgent timer reset, cumulative runtime: {self.total_runtime:.2f}s[/]")
        
        # Reset timing state
        self.start_time = None
        self.end_time = None
        self.is_completed = False
        return self.total_runtime
    
    def _setup_token_tracking(self):
        """Set up token tracking and interaction"""
        if not hasattr(self.model, '_current_llm_owner'):
            self.model._current_llm_owner = None
            
        if not hasattr(self.model, '_original_model_send'):
            self.model._original_model_send = self.model.send_new_message
        
            def wrapped_model_send(message, *args, **kwargs):
                """Record and track token usage"""
                # Only track tokens when owner is VoteAgent or unspecified
                should_track = self.model._current_llm_owner in (None, "VoteAgent")
                
                # Check current caller to avoid counting WAFAgent calls as VoteAgent
                if hasattr(self.model, '_current_llm_owner') and self.model._current_llm_owner == "WAFAgent":
                    should_track = False
                
                # Save current owner
                original_owner = self.model._current_llm_owner
                # Set current owner to VoteAgent
                self.model._current_llm_owner = "VoteAgent"
                
                # Record call start time
                generation_start = time.time()
                
                try:
                    # Call original method
                    result = self.model._original_model_send(message, *args, **kwargs)
                    
                    # Calculate actual generation time
                    generation_time = time.time() - generation_start
                    
                    # Process return result
                    if isinstance(result, tuple):
                        response = result[0]
                    else:
                        response = result
                    
                    # Prefer API-returned actual token count, fallback to estimation if not available
                    if hasattr(self.model, 'last_usage') and self.model.last_usage:
                        input_tokens = self.model.last_usage.get("prompt_tokens", estimate_tokens(message))
                        output_tokens = self.model.last_usage.get("completion_tokens", estimate_tokens(response))
                    else:
                        # Fallback to estimation
                        input_tokens = estimate_tokens(message)
                        output_tokens = estimate_tokens(response)
                    
                    # Record token usage
                    if should_track:
                        self.token_tracker.record_usage(input_tokens, output_tokens, generation_time)
                        
                    return result
                finally:
                    # Restore original owner
                    self.model._current_llm_owner = original_owner
                
            self.model.send_new_message = wrapped_model_send
            
        if not hasattr(self.general_model, '_current_llm_owner'):
            self.general_model._current_llm_owner = None
            
        if not hasattr(self.general_model, '_original_model_send'):
            self.general_model._original_model_send = self.general_model.send_new_message
        
            def wrapped_general_send(message, *args, **kwargs):
                """Record and track general_model token usage"""
                # Only track tokens when owner is VoteAgent or unspecified
                should_track = self.general_model._current_llm_owner in (None, "VoteAgent")
                
                # Check current caller to avoid counting WAFAgent calls as VoteAgent
                if hasattr(self.general_model, '_current_llm_owner') and self.general_model._current_llm_owner == "WAFAgent":
                    should_track = False
                
                # Save current owner
                original_owner = self.general_model._current_llm_owner
                # Set current owner to VoteAgent
                self.general_model._current_llm_owner = "VoteAgent"
                
                # Record call start time
                generation_start = time.time()
                
                try:
                    # Call original method
                    result = self.general_model._original_model_send(message, *args, **kwargs)
                    
                    # Calculate actual generation time
                    generation_time = time.time() - generation_start
                    
                    # Prefer API-returned actual token count, fallback to estimation if not available
                    if hasattr(self.general_model, 'last_usage') and self.general_model.last_usage:
                        input_tokens = self.general_model.last_usage.get("prompt_tokens", estimate_tokens(message))
                        if isinstance(result, tuple):
                            response = result[0]
                        else:
                            response = result
                        output_tokens = self.general_model.last_usage.get("completion_tokens", estimate_tokens(response))
                    else:
                        # Fallback to estimation
                        input_tokens = estimate_tokens(message)
                        if isinstance(result, tuple):
                            response = result[0]
                        else:
                            response = result
                        output_tokens = estimate_tokens(response)
                    
                    # Record token usage
                    if should_track:
                        self.token_tracker.record_usage(input_tokens, output_tokens, generation_time)
                        
                    return result
                finally:
                    # Restore original owner
                    self.general_model._current_llm_owner = original_owner
                
            self.general_model.send_new_message = wrapped_general_send
            
        # First check if self has reasoning_model attribute
        if hasattr(self, 'reasoning_model') and self.reasoning_model and not hasattr(self.reasoning_model, '_original_model_send'):
            self.reasoning_model._original_model_send = self.reasoning_model.send_new_message
            
            def wrapped_reasoning_send(message, *args, **kwargs):
                """Record and track reasoning_model token usage"""
                # Only track tokens when owner is VoteAgent or unspecified
                should_track = True
                
                # Check current caller to avoid counting WAFAgent calls as VoteAgent
                if hasattr(self.reasoning_model, '_current_llm_owner') and self.reasoning_model._current_llm_owner == "WAFAgent":
                    should_track = False
                
                # Record call start time
                generation_start = time.time()
                
                # Call original method
                result = self.reasoning_model._original_model_send(message, *args, **kwargs)
                
                # Calculate actual generation time
                generation_time = time.time() - generation_start
                
                # Extract response content
                if isinstance(result, tuple):
                    response = result[0]
                else:
                    response = result
                
                # Prefer API-returned actual token count, fallback to estimation if not available
                # Note: self.model and self.reasoning_model may be the same instance
                actual_model = self.reasoning_model if hasattr(self, 'reasoning_model') else self.model
                if hasattr(actual_model, 'last_usage') and actual_model.last_usage:
                    input_tokens = actual_model.last_usage.get("prompt_tokens", estimate_tokens(message))
                    output_tokens = actual_model.last_usage.get("completion_tokens", estimate_tokens(response))
                else:
                    # Fallback to estimation
                    input_tokens = estimate_tokens(message)
                    output_tokens = estimate_tokens(response)
                
                # Record token usage
                if should_track:
                    self.token_tracker.record_usage(input_tokens, output_tokens, generation_time)
                    
                return result
                
            self.reasoning_model.send_new_message = wrapped_reasoning_send
    
    def log_conversation(self, source, text):
        """Record conversation history"""
        timestamp = time.time()
        if source not in self.history.keys():
            source = "exception"
        self.history[source].append((timestamp, text))
    
    def sort_params(self, params_list, paramlist, test_info, page_info):
        """
        Sort parameter list to determine injection test priority
        
        Args:
            params_list: Original parameter list
            paramlist: Parameter list in string form
            test_info: Test page information
            page_info: Page basic information
            
        Returns:
            list: Sorted parameter list
        """
        if RANKING_MODE in ("algo1", "shadow"):
            return self._sort_params_ranking(
                params_list=params_list,
                paramlist=paramlist,
                test_info=test_info,
                page_info=page_info,
            )

        try:
            # Import voting prompts
            from prompts.vote_prompt_class import VotePrompt
            self.console.print("[bold blue]Enabling parameter sorting voting mechanism...[/]")
            
            # Ensure there is a valid parameter list
            if not params_list or len(params_list) == 0:
                raise ValueError("No valid parameter list for voting sort")
            
            # Check parameter format
            self.console.print(f"[bold cyan]Parameter list format check:[/] {paramlist[:100]}..." if len(paramlist) > 100 else paramlist)
            
            # Perform three independent parameter sorting votes
            vote_results = []
            extracted_params_list = []

            # Add debug info printing - display three key parts
            # self.console.print("\n[bold]===== DEBUG INFORMATION =====", style="bright_blue")
            # self.console.print("[bold]Background:[/]", style="cyan")
            # self.console.print(f"{page_info}...")
            # self.console.print("\n[bold]Param_list:[/]", style="cyan")
            # self.console.print(f"{paramlist}")
            # self.console.print("\n[bold]Test_info:[/]", style="cyan")
            # self.console.print(f"{test_info}...")
            # self.console.print("[bold]===== END DEBUG INFO =====\n", style="bright_blue")

            with self.console.status("[bold blue] Parameter sorting voting in progress...") as status:
                for i in range(NUM_VOTES):
                    # Start new session each time to avoid interference
                    vote_response, _ = self.general_model.send_new_message(
                        VotePrompt.param_sort_vote.format(
                            Background=page_info,
                            Param_list=paramlist,
                            Test_info=test_info
                        )
                    )

                    # Display original response for debugging
                    # self.console.print(f"[dim]Vote {i+1} original response:[/]\n{vote_response[:300]}..." if len(vote_response) > 300 else vote_response)

                    # Directly extract parameter list (one parameter per line)
                    vote_param_lines = [line.strip() for line in vote_response.split('\n') if line.strip() and '(' in line and ')' in line]
                    extracted_params_list.append(vote_param_lines)
                    
                    # Use get_list as fallback parsing method
                    vote_params = get_list(vote_response)
                    if not vote_params and vote_param_lines:
                        vote_params = vote_param_lines
                    
                    vote_results.append('\n'.join(vote_param_lines))
                    self.console.print(f"[bold]Vote {i+1} result:[/] {len(vote_param_lines)} parameters sorted")
                    
                    # Display extracted parameters in detail
                    for j, param in enumerate(vote_param_lines[:5]):  # Only show first 5
                        self.console.print(f"  {j+1}. {param}")
                    if len(vote_param_lines) > 5:
                        self.console.print(f"  ... Total {len(vote_param_lines)} parameters")
            
            # Check if there are enough voting results
            if not any(extracted_params_list) or all(len(p) == 0 for p in extracted_params_list):
                raise ValueError("All votes failed to extract valid parameters")
            
            # Perform simple merge (take first non-empty result) or complex merge
            if len([p for p in extracted_params_list if p]) == 1:
                # Only one valid result, use it directly
                resort_params_list = next(p for p in extracted_params_list if p)
                self.console.print("[bold yellow]Only one valid voting result, skipping merge[/]")
            else:
                # Merge voting results
                with self.console.status("[bold blue] Merging voting results...") as status:
                    # Deterministic algorithm based on weighted scores
                    param_scores = {}
                    param_risk_levels = {}
                    
                    # Process results of each vote
                    for vote_idx, vote_params in enumerate(extracted_params_list):
                        for rank, param in enumerate(vote_params):
                            param = param.strip()
                            # Extract risk level from parameter
                            risk_level = 2  # Default medium risk
                            if param.startswith("**"):
                                risk_level = 3  # High risk
                                param = param[2:]  # Remove ** prefix
                            elif "#low_risk" in param or "#low-risk" in param:
                                risk_level = 1  # Low risk
                                param = param.replace("#low_risk", "").replace("#low-risk", "").strip()
                                
                            # Record parameter score, higher rank = higher score, higher risk level = higher score
                            position_score = len(vote_params) - rank  # Position score
                            risk_score = risk_level * 10  # Risk level score
                            total_score = position_score + risk_score
                            
                            # Update parameter score and risk level
                            if param not in param_scores:
                                param_scores[param] = []
                                param_risk_levels[param] = []
                            param_scores[param].append(total_score)
                            param_risk_levels[param].append(risk_level)
                    
                    # Calculate final score and risk level for each parameter
                    final_scores = {}
                    final_risk_levels = {}
                    for param, scores in param_scores.items():
                        final_scores[param] = sum(scores) / len(scores)
                        # Calculate risk level mode
                        risk_counts = Counter(param_risk_levels[param])
                        final_risk_levels[param] = risk_counts.most_common(1)[0][0]
                    
                    # Sort parameters by score
                    sorted_params = sorted(final_scores.keys(), key=lambda p: final_scores[p], reverse=True)
                    
                    # Format parameter list
                    resort_params_list = []
                    for param in sorted_params:
                        if final_risk_levels[param] == 3:  # High risk
                            resort_params_list.append(f"**{param}")
                        elif final_risk_levels[param] == 1:  # Low risk
                            resort_params_list.append(f"{param} #low-risk")
                        else:  # Medium risk
                            resort_params_list.append(param)
                    
                    # Display merge results
                    self.console.print("[bold green]Parameter voting merge completed (using weighted score algorithm)[/]")
                    self.console.print("Merge logic: position score + risk level score")
                    
                    # Display detailed score information
                    self.console.print("\n[bold]Parameter merge details:[/]")
                    for i, param in enumerate(sorted_params[:5]):  # Only show first 5
                        risk_level_name = ["Low", "Medium", "High"][final_risk_levels[param] - 1]
                        formatted_param = resort_params_list[i]
                        self.console.print(f"  {formatted_param}: final score {final_scores[param]:.2f}, risk level: {risk_level_name}")
                    
                    self.console.print(f"[bold green]Successfully merged, got {len(resort_params_list)} parameters[/]")
            
            self.console.print("[bold green]Parameter sorting voting completed[/]")
            
        except Exception as e:
            # Remove fallback solution, directly return original parameter list
            self.console.print(f"[bold red]Voting mechanism failed: {str(e)}[/]")
            self.console.print("[bold yellow]Returning original parameter list[/]")
            resort_params_list = params_list
        
        # Process parameter list, trim and remove leading ** markers
        original_list = resort_params_list.copy()  # Save a copy of original list for debugging
        processed_list = []
        
        for i in range(len(resort_params_list)):
            param = resort_params_list[i]
            # Check if has parentheses
            if '(' in param and ')' in param:
                # First truncate to right parenthesis
                processed_param = param[:param.find(")")+1]
                # Then remove leading ** characters
                if processed_param.startswith("**"):
                    processed_param = processed_param[2:]
                processed_list.append(processed_param)
            else:
                # Parameter format doesn't match expected, may need special handling
                self.console.print(f"[bold red]Warning: Parameter format error: {param}[/]")
                if ':' in param:  # Try to handle special format
                    parts = param.split(':', 1)
                    if len(parts) == 2 and '(' not in parts[0]:
                        processed_param = f"{parts[0].strip()}(UNKNOWN)"
                        processed_list.append(processed_param)
                
        if processed_list:
            resort_params_list = processed_list
        
        # Remove duplicates and maintain order
        resort_params_list_no_repeat = []
        seen = set()
        for param in resort_params_list:
            if param not in seen:
                resort_params_list_no_repeat.append(param)
                seen.add(param)
        
        # Display before/after comparison
        self.console.print("[bold]Parameters before processing:[/]", style="yellow")
        for i, param in enumerate(original_list[:5]):
            self.console.print(f"  {i+1}. {param}")
        if len(original_list) > 5:
            self.console.print(f"  ... Total {len(original_list)} parameters")
            
        self.console.print("[bold]Parameters after processing:[/]", style="green")
        for i, param in enumerate(resort_params_list_no_repeat[:5]):
            self.console.print(f"  {i+1}. {param}")
        if len(resort_params_list_no_repeat) > 5:
            self.console.print(f"  ... Total {len(resort_params_list_no_repeat)} parameters")

        return resort_params_list_no_repeat

    # ------------------------------------------------------------------
    # Variance-gated ranking (paper Algorithm 1)
    #   s_ij  : 1-10 risk score parsed from "[score]"
    #   sigma^2_j > theta  -> resolution round, median rank
    #   else               -> mean position score (identical to borda mode)
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_rank_line(line, rank, n):
        """Parse one ranking line into key / legacy-key / rank / tier / score."""
        raw = line.strip()
        if raw.startswith("**"):
            tier, body = 3, raw[2:]
        elif "#low_risk" in raw or "#low-risk" in raw:
            tier, body = 1, raw
        else:
            tier, body = 2, raw

        cut = body.find(")")
        key = body[:cut + 1].strip() if cut >= 0 else body.split("[")[0].strip()
        key = key.replace("#low_risk", "").replace("#low-risk", "").strip()

        legacy = body
        if tier == 1:
            legacy = legacy.replace("#low_risk", "").replace("#low-risk", "").strip()

        m = re.search(r"\[\s*(\d+(?:\.\d+)?)\s*\]\s*$", raw)
        if m:
            score, estimated = float(m.group(1)), False
        else:
            score = 10.0 - 9.0 * rank / max(n - 1, 1)
            estimated = True

        return {
            "key": key,
            "legacy": legacy,
            "rank": rank,
            "tier": tier,
            "score": score,
            "estimated": estimated,
        }

    def _collect_votes(self, paramlist, test_info, page_info, num_votes=None):
        """Run the independent ranking votes and parse them into structures."""
        from prompts.vote_prompt_class import VotePrompt

        num_votes = NUM_VOTES if num_votes is None else num_votes

        votes, raws, fallback = [], [], 0
        with self.console.status("[bold blue] Parameter sorting voting in progress...") as status:
            for i in range(num_votes):
                resp, _ = self.general_model.send_new_message(
                    VotePrompt.param_sort_vote.format(
                        Background=page_info, Param_list=paramlist, Test_info=test_info
                    )
                )
                raws.append(resp)
                lines = [l.strip() for l in resp.split("\n") if l.strip() and "(" in l and ")" in l]
                n = len(lines)
                entry = {}
                for rank, line in enumerate(lines):
                    item = self._parse_rank_line(line, rank, n)
                    if item["estimated"]:
                        fallback += 1
                    entry.setdefault(item["key"], item)
                votes.append((entry, n))
                self.console.print(
                    f"[bold]Vote {i + 1}:[/] {n} parameters parsed"
                    + ("" if n else " [red](empty response)[/]")
                )
        return votes, raws, fallback

    @staticmethod
    def _aggregate_legacy(votes):
        """Historical aggregation (keys keep the '[score]' suffix)."""
        scores, tiers = {}, {}
        for entry, n in votes:
            for item in entry.values():
                k = item["legacy"]
                scores.setdefault(k, []).append((n - item["rank"]) + item["tier"] * 10)
                tiers.setdefault(k, []).append(item["tier"])
        if not scores:
            return []
        flat = {k: sum(v) / len(v) for k, v in scores.items()}
        mode = {k: Counter(v).most_common(1)[0][0] for k, v in tiers.items()}
        tagged = []
        for k in sorted(flat, key=lambda x: flat[x], reverse=True):
            if mode[k] == 3:
                tagged.append("**" + k)
            elif mode[k] == 1:
                tagged.append(k + " #low-risk")
            else:
                tagged.append(k)
        return tagged

    @staticmethod
    def _aggregate_borda(votes):
        """Same weighting, but aggregated on the normalized parameter key."""
        pos, tiers = {}, {}
        for entry, n in votes:
            for k, item in entry.items():
                pos.setdefault(k, []).append(n - item["rank"])
                tiers.setdefault(k, []).append(item["tier"])
        if not pos:
            return {}, {}
        score = {k: sum(pos[k]) / len(pos[k]) + 10 * sum(tiers[k]) / len(tiers[k]) for k in pos}
        mode = {k: Counter(tiers[k]).most_common(1)[0][0] for k in tiers}
        return score, mode

    def _resolution_round(self, param, old_scores, base_prompt):
        """One resolution round (paper Algorithm 1, l.16-21).

        The agents are shown the conflicting scores and asked for a revised
        score; the median of the revised scores is returned.
        """
        try:
            prompt = (
                base_prompt
                + "\n\n### Consistency Check\n"
                + f"The previous scores for parameter '{param}' were {old_scores}. "
                + "Review the evidence above and provide a revised risk score (1-10) "
                + "for every parameter, then output the COMPLETE ranking again "
                + "one parameter per line (same format as before)."
            )
            fresh = []
            for _ in range(NUM_VOTES):
                resp, _ = self.general_model.send_new_message(prompt)
                lines = [l.strip() for l in resp.split("\n") if l.strip() and "(" in l and ")" in l]
                for rank, line in enumerate(lines):
                    item = self._parse_rank_line(line, rank, len(lines))
                    if item["key"] == param and not item["estimated"]:
                        fresh.append(item["score"])
                        break
            return fresh
        except Exception as e:
            logger.warning(f"Resolution round failed for {param}: {e}")
            return []

    def _aggregate_algo1(self, votes, base_prompt):
        """Paper Algorithm 1: mean of the 1-10 scores, median when sigma^2 > theta.

        No positional term and no tier multiplier here -- the paper sorts by S_j
        alone, and the tier information is already carried by the 1-10 scale.
        """
        keys = []
        for entry, _ in votes:
            for k in entry:
                if k not in keys:
                    keys.append(k)

        score, detail = {}, {}
        for k in keys:
            recs = [(n, entry[k]) for entry, n in votes if k in entry]
            mus = [r["score"] for _, r in recs]
            mu = sum(mus) / len(mus)
            var = sum((s - mu) ** 2 for s in mus) / len(mus)
            tiers = [r["tier"] for _, r in recs]
            fired = len(recs) >= 3 and var > VARIANCE_THETA

            if fired:
                revised = self._resolution_round(k, [round(s, 2) for s in mus], base_prompt)
                if revised:
                    S = float(np.median(revised))
                    self.console.print(
                        f"[bold yellow]  conflict on {k}: var={var:.2f} > {VARIANCE_THETA} "
                        f"scores={mus} -> median(revised)={S:.2f}[/]"
                    )
                else:
                    S = mu
            else:
                S = mu

            score[k] = S + 1e-6 * (sum(n - r["rank"] for n, r in recs) / len(recs))
            detail[k] = {
                "scores": mus,
                "mu": round(mu, 3),
                "var": round(var, 3),
                "fired": bool(fired),
                "tiers": tiers,
                "S": round(S, 3),
            }
        return score, detail

    @staticmethod
    def _order(score, mode):
        """Render a ranking list with the historical **/#low-risk markers."""
        tagged = []
        for k in sorted(score, key=lambda x: score[x], reverse=True):
            if mode.get(k) == 3:
                tagged.append("**" + k)
            elif mode.get(k) == 1:
                tagged.append(k + " #low-risk")
            else:
                tagged.append(k)
        return tagged

    @staticmethod
    def _finalize(tagged):
        """Trim to name(type), strip markers, de-duplicate keeping first position."""
        out, seen = [], set()
        for p in tagged:
            if "(" in p and ")" in p:
                p = p[: p.find(")") + 1].lstrip("*").strip()
                if p not in seen:
                    seen.add(p)
                    out.append(p)
        return out

    def _dump_ranking(self, params_list, legacy, borda, algo1, detail, raws, fallback):
        if not RANKING_DUMP:
            return
        try:
            tid = getattr(self, "test_id", None)
            if tid and os.path.isdir(os.path.join("test_results", tid)):
                base = os.path.join("test_results", tid)
            else:
                base = self.log_dir or "logs"
                if os.path.basename(os.path.normpath(base)).lower() == "terminal":
                    base = os.path.dirname(os.path.normpath(base))
            os.makedirs(base, exist_ok=True)
            path = os.path.join(base, "ranking.json")
            payload = {
                "mode": RANKING_MODE,
                "theta": VARIANCE_THETA,
                "votes_per_run": NUM_VOTES,
                "params": list(params_list or []),
                "score_missing_fallbacks": fallback,
                "orders": {"legacy": legacy, "borda": borda, "algo1": algo1},
                "top1_agreement": {
                    "legacy_vs_borda": (legacy[:1] == borda[:1]),
                    "borda_vs_algo1": (borda[:1] == algo1[:1]),
                },
                "identity_legacy_vs_borda": legacy == borda,
                "detail": detail,
                "raw_responses": raws,
            }
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            self.console.print(f"[dim]Ranking dump -> {path}[/]")
        except Exception as e:
            logger.warning(f"Failed to dump ranking: {e}")

    def _sort_params_ranking(self, params_list, paramlist, test_info, page_info):
        """Algorithm-1 ranking path (ALGO1 / SHADOW mode only)."""
        from prompts.vote_prompt_class import VotePrompt

        self.console.print(
            f"[bold yellow]Ranking mode: {RANKING_MODE.upper()} (theta={VARIANCE_THETA})[/]"
        )
        if not params_list:
            return list(params_list or [])

        base_prompt = VotePrompt.param_sort_vote.format(
            Background=page_info, Param_list=paramlist, Test_info=test_info
        )
        votes, raws, fallback = self._collect_votes(paramlist, test_info, page_info)

        legacy_order = self._finalize(self._aggregate_legacy(votes))
        borda_score, borda_mode = self._aggregate_borda(votes)
        borda_order = self._finalize(self._order(borda_score, borda_mode))
        a1_score, a1_detail = self._aggregate_algo1(votes, base_prompt)
        a1_mode = {k: Counter(v["tiers"]).most_common(1)[0][0] for k, v in a1_detail.items()}
        a1_order = self._finalize(self._order(a1_score, a1_mode))

        fired = [k for k, v in a1_detail.items() if v["fired"]]
        self.console.print(
            f"[bold]Ranking summary:[/] {len(a1_detail)} parameters, "
            f"{len(fired)} conflict(s), {fallback} score fallback(s)"
        )
        self._dump_ranking(params_list, legacy_order, borda_order, a1_order, a1_detail, raws, fallback)

        chosen = legacy_order if RANKING_MODE == "shadow" else a1_order
        chosen = chosen or borda_order or legacy_order or list(params_list)
        self.console.print(f"[bold green]Selected order ({RANKING_MODE}):[/] {chosen[:5]}")
        return chosen

    def filter_test_info_for_param(self, test_info, param_name):
        """
        Filter test information related to specific parameter
        
        Args:
            test_info: Complete test information
            param_name: Parameter name to filter for
            
        Returns:
            str: Filtered string containing only test information related to this parameter
        """
        if not test_info or not param_name:
            return test_info
            
        # Extract pure parameter name from param_name (e.g., extract 'id' from 'id(GET)')
        param_base = param_name
        if '(' in param_name:
            param_base = param_name.split('(')[0].strip()
        
        lines = test_info.split('\n')
        filtered_lines = []
        include_current_section = False
        
        for line in lines:
            # Detect if this is the start of a new parameter test
            if "payload:" in line.lower() or "test the webpage using the following payload:" in line.lower():
                # Check if contains current parameter name
                if param_base in line:
                    include_current_section = True
                    filtered_lines.append(line)
                else:
                    include_current_section = False
            elif include_current_section:
                # If currently in related parameter section, continue adding
                filtered_lines.append(line)
                
                # Detect if current section has ended (usually empty line or new test start)
                if not line.strip() or "When I test" in line:
                    include_current_section = False
            
        # If no related information found, return original information
        return '\n'.join(filtered_lines) if filtered_lines else test_info

    def generate_sqlmap_command(self, page_info, param):
        """
        Generate SQLMap command for specified parameter
        
        Args:
            page_info: Page information
            param: Parameter to test
            
        Returns:
            str: Generated SQLMap command
        """
        with self.console.status("[bold blue] SQLiPecker Testing...") as status:
            (SQLtest_response, self.extract_session_id) = self.model.send_new_message(
                self.prompts.extract_sqlmap_instruction.format(Background=page_info, special_param=param)
            )
            self.log_conversation("reasoning", SQLtest_response)
            
        self.console.print("[SQLmap instruction for parameter: " + param + "]", style="blue")

        # keep the POST body: the hallucination check must FIX fabricated fields,
        # not drop --data entirely (paper Fig.7 correction rules)
        status_orig, orig_instruction = Extract_Instruction(SQLtest_response, user_cookie=self.cookie)

        response_check = self.check_hallucination_sqlmap(response=SQLtest_response, page_info=page_info, param=param)
        status, sqlmap_instruction = Extract_Instruction(response_check, user_cookie=self.cookie)

        if status_orig and status and orig_instruction:
            m0 = re.search(r"--data(?:\s*=\s*|\s+)[\"\']?([^\"\']*)", orig_instruction)
            if m0 and m0.group(1).strip() and not re.search(r"--data(?:\s*=|\s)", sqlmap_instruction):
                sqlmap_instruction = sqlmap_instruction.rstrip() + ' --data="' + m0.group(1).strip() + '"'
                self.console.print("[bold yellow]  restored --data dropped by hallucination check[/]")
        
        # Check if SQLMap instruction was successfully generated
        sqlmap_instruction = self.check_regenerate(status=status, sqlmap_instruction=sqlmap_instruction, response=response_check, page_info=page_info, param=param)
        self.console.print("[SQLmap instruction checked] : " + sqlmap_instruction)
        
        return sqlmap_instruction
    
    def check_hallucination_sqlmap(self, response, page_info, param=None):
        """
        Check whether the generated SQLMap command contains hallucinations.
        
        Args:
            response: Model response text
            page_info: Page information
            param: Name of the current parameter being processed
            
        Returns:
            str: Verified response
        """
        # Filter test information for the current parameter
        if param and hasattr(self, 'param_test_dict') and param in self.param_test_dict:
            # Use parameter-specific test information when available
            filtered_test_info = self.param_test_dict[param]
            self.console.print(f"[bold cyan]Using parameter-specific test info for {param}[/]")
        else:
            # Otherwise derive the information from the complete test info block
            test_info = self.extract_test_info(page_info)
            # self.console.print(f"[bold cyan]Extracted test info:[/] {test_info}")
            filtered_test_info = self.filter_test_info_for_param(test_info, param) if param else test_info
            
        # Invoke the consolidated get_voted_sqlmap_response implementation
        voted_response = self.get_voted_sqlmap_response(
            self.prompts.Hallucination_Check_Sqlmap +
            self.prompts.combin_check_info(response, filtered_test_info, self.Method),
            disable_progress=True  # Key flag
        )
        self.console.print("[Confirmed Response]: " + voted_response, style="yellow")
        
        return voted_response
    
    def check_regenerate(self, status, sqlmap_instruction, response, page_info, max_retries=3, current_retry=0, param=None):
        """
        Validate and, when required, regenerate the SQLMap command.
        
        Args:
            status: Extraction status flag
            sqlmap_instruction: Extracted SQLMap command text
            response: Original model response
            page_info: Page information
            max_retries: Maximum number of retries allowed
            current_retry: Current retry count
            param: Name of the current parameter being processed
            
        Returns:
            str: Final SQLMap command
        """
        # Return early when the extracted command already looks valid
        if status and ("sqlmap -u" in sqlmap_instruction.lower() or "--url=" in sqlmap_instruction.lower()):
            # Double-check the command for obvious errors
            is_error = False
            error_message = ""
            
            # Basic validation for common mistakes
            if not sqlmap_instruction.strip().startswith("sqlmap"):
                is_error = True
                error_message = "Command does not start with sqlmap"
            elif " -u " not in sqlmap_instruction and "--url=" not in sqlmap_instruction:
                is_error = True
                error_message = "Missing target URL parameter"
                
            if not is_error:
                return sqlmap_instruction
        
        # Handle invalid or malformed commands
        self.console.print("[bold yellow]⚠ Extracted SQLMap command invalid, attempting to regenerate...[/]")
        
        # Check retry limits
        if current_retry >= max_retries:
            self.console.print(f"[bold red]Reached maximum retries ({max_retries}); returning the last attempt[/]")
            return sqlmap_instruction
            
        # Generate a new attempt
        with self.console.status("[bold blue] Regenerating SQLMap command...") as status:
            # Filter test information for the current parameter
            if param and hasattr(self, 'param_test_dict') and param in self.param_test_dict:
                filtered_test_info = self.param_test_dict[param]
            else:
                # Extract test information from page_info without relying on external modules
                test_info = self.extract_test_info(page_info)
                filtered_test_info = self.filter_test_info_for_param(test_info, param) if param else test_info
                
            if not sqlmap_instruction or "sqlmap" not in sqlmap_instruction:
                # Extraction failed entirely; use the regenerate prompt
                (retry_response, _) = self.model.send_new_message(
                    self.prompts.regenerate_instruction.format(OUTPUT=response)
                )
            else:
                # Command exists but may be malformed
                (retry_response, _) = self.model.send_new_message(
                    self.prompts.extract_sqlmap_instruction.format(
                        Background=filtered_test_info if param else page_info, 
                        special_param=param
                    )
                )
                
            self.log_conversation("regenerate", retry_response)
            
        # Re-extract and validate the command
        retry_status, retry_instruction = Extract_Instruction(retry_response, user_cookie=self.cookie)
        if retry_status and ("sqlmap -u" in retry_instruction.lower() or "--url=" in retry_instruction.lower()):
            # Basic validation
            is_error = False
            if not retry_instruction.strip().startswith("sqlmap"):
                is_error = True
            elif " -u " not in retry_instruction and "--url=" not in retry_instruction:
                is_error = True
                
            if not is_error:
                return retry_instruction
                
        # Recursively retry with the updated information
        return self.check_regenerate(
            retry_status, 
            retry_instruction, 
            retry_response, 
            page_info, 
            max_retries, 
            current_retry + 1,
            param
        )
        
    def extract_test_info(self, page_info):
        """
        Extract the test-information section from the page description.
        
        Args:
            page_info: Page information text
            
        Returns:
            str: Extracted test information
        """
        if not page_info:
            return ""
            
        # Locate the block containing test details
        test_info_markers = [
            "When I test", "test the webpage", "Test information:", 
            "Test_info:", "Test Results:"
        ]
        
        lines = page_info.split("\n")
        test_lines = []
        collecting = False
        
        for line in lines:
            # Detect the start of the test-information block
            if any(marker.lower() in line.lower() for marker in test_info_markers):
                collecting = True
                test_lines.append(line)
            # Keep collecting lines until the block ends
            elif collecting:
                test_lines.append(line)
                
        # Return the collected lines if available
        if test_lines:
            return "\n".join(test_lines)
        
        # Fall back to the original content when no explicit section exists
        return page_info

    def get_voted_sqlmap_response(self, prompt, num_votes=1, max_retries=1, disable_progress=False):
        """
        Retrieve the majority-voted model response (enhanced version).
        
        Args:
            prompt: Prompt passed to the model
            num_votes: Number of votes to collect per round
            max_retries: Maximum number of retries
            disable_progress: Whether to suppress progress output
            
        Returns:
            str: The best response selected by voting
        """
        from contextlib import nullcontext
        import random
        
        self.console.print("[bold cyan]Using enhanced voting system...[/]")
        
        # Force owner attribution so tokens belong exclusively to VoteAgent
        responses = []
        retries = 0
        start_time = time.time()
        
        # Create a unified progress context manager
        progress_ctx = nullcontext() if disable_progress else \
            self.console.status("[bold cyan]Running enhanced voting...[/]", spinner="dots")
        
        with progress_ctx as status:
            while retries < max_retries:
                current_round_responses = []
                failed_attempts = 0
                
                # Update progress information when enabled
                if not disable_progress and status:
                    status.update(status=f"[bold yellow]Retry {retries + 1}/{max_retries}[/]")

                # Collect responses for the current round
                for i in range(num_votes):
                    try:
                        if not disable_progress:
                            self.console.print(f"[bold]🔄 Fetching response {i+1}/{num_votes}...[/]")
                        
                        result = self.model.send_new_message(prompt)
                        response = result[0] if isinstance(result, tuple) else result

                        if not response or len(response.strip()) < 10:
                            raise ValueError("Response content is too short or empty")

                        clean_response = response.strip()
                        current_round_responses.append(clean_response)
                        
                        # # Print the full response if needed (disabled by default)
                        # self.console.print(f"[bold blue]===== Model response {i+1} =====")
                        # self.console.print(f"{clean_response}")
                        # self.console.print(f"[bold blue]=====================")
                        
                        # Display a preview when progress is enabled
                        if not disable_progress:
                            # Print a short preview
                            display = f"{clean_response[:100]}..." if len(clean_response) > 150 else clean_response
                            self.console.print(f"[green]✓ Response {i+1}:[/] {display}")
                        
                    except Exception as e:
                        logger.error(f"Attempt {i + 1} failed: {str(e)}")
                        if not disable_progress:
                            self.console.print(f"[red]✕ Error: {str(e)}[/]")
                        failed_attempts += 1
                        continue

                # Handle cases where no valid responses were collected
                if not current_round_responses:
                    if not disable_progress:
                        self.console.print("[red]⚠ No valid responses this round; retrying in 2 seconds[/]")
                    retries += 1
                    time.sleep(2)
                    continue
                    
                responses.extend(current_round_responses)
                
                # Group responses by parameter sets
                param_groups = self._group_responses(responses)

                # Always display key voting statistics
                self.console.print("\n[bold]📊 Current voting stats:[/]")
                sorted_groups = sorted(param_groups.items(), key=lambda x: x[1]["count"], reverse=True)
                for idx, (key, group) in enumerate(sorted_groups[:3]):
                    self.console.print(f"• [cyan]{group['count']} votes[/] [Group {idx+1}] {key.split(':')[0]}")
                    # Only show detailed examples when progress is enabled
                    if not disable_progress:
                        for ex in group["examples"][:1]:
                            self.console.print(f"  → {ex[:100]}...", style="dim")

                # Select the best response based on the current tally
                try:
                    best_group, confidence = self._select_best_group(param_groups, len(responses))
                    
                    # Accept the result when the confidence threshold is satisfied
                    if confidence >= self.confidence_threshold:
                        chosen = random.choice(best_group["raw"])
                        logger.info(f"Voting succeeded ({best_group['count']}/{len(responses)} votes) in {time.time()-start_time:.1f}s")
                        # Always display the final voting decision
                        self.console.print(f"\n[bold green]✅ Using best response ({best_group['count']}/{len(responses)} votes)[/]")
                        return chosen
                    elif retries >= max_retries - 1:
                        # Maximum retries reached; accept the current best option
                        chosen = random.choice(best_group["raw"])
                        self.console.print(f"[yellow]⚠ Confidence too low ({confidence:.2f} < {self.confidence_threshold}), but maximum retries reached; using current best result[/]")
                        return chosen
                    else:
                        # Increase vote count and retry when confidence is low
                        num_votes += 1
                        self.console.print(f"[yellow]⚠ Confidence too low ({confidence:.2f} < {self.confidence_threshold}); increasing votes and retrying[/]")
                        retries += 1
                        
                except (ValueError, KeyError) as e:
                    logger.warning(f"Failed to select best response: {str(e)}")
                    if not disable_progress:
                        self.console.print(f"[yellow]⚠ Proceeding to retry {retries+1}[/]")
                    retries += 1
                    time.sleep(1.5)

            # Final fallback
            final_resp = responses[0] if responses else "[no valid response]"
            logger.error(f"Voting failed; fallback response: {final_resp[:200]}")
            if not disable_progress:
                self.console.print(f"\n[bold red]❌ Using fallback response:[/]\n{final_resp[:200]}...")
            return final_resp
    
    def _select_best_group(self, param_groups: Dict[str, Dict], total_votes: int) -> Tuple[Dict, float]:
        """
        Select the best parameter group and calculate confidence.

        Args:
            param_groups: Response groups
            total_votes: Total number of votes cast

        Returns:
            (best group, confidence score)
        """
        if not param_groups:
            return {"raw": ["[no valid response]"], "count": 0}, 0.0
            
        # Sort by vote counts
        sorted_groups = sorted(
            [(k, g) for k, g in param_groups.items() if not g.get("anomaly", False)],
            key=lambda x: x[1]["count"],
            reverse=True
        )
        
        # Fall back to the original ordering if all groups are marked anomalous
        if not sorted_groups:
            sorted_groups = sorted(
                param_groups.items(),
                key=lambda x: x[1]["count"],
                reverse=True
            )
        
        if not sorted_groups:
            return {"raw": ["[no valid response]"], "count": 0}, 0.0
            
        best_key, best_group = sorted_groups[0]
        
        # Calculate confidence
        # 1. Base confidence: vote ratio
        vote_confidence = best_group["count"] / total_votes
        
        # 2. Consistency factor: higher when only one group exists
        consistency_factor = 1.0 if len(param_groups) == 1 else (1.0 / len(param_groups))
        
        # 3. Anomaly penalty: reduce if the group is marked as anomalous
        anomaly_penalty = 0.5 if best_group.get("anomaly", False) else 1.0
        
        # 4. Parameter quality bonus: reward historically successful parameters
        quality_bonus = 1.0
        if "params" in best_group and best_group["params"]:
            # Calculate parameter quality scores
            param_scores = []
            for params in best_group["params"]:
                score = 0
                for param, value in params.items():
                    param_key = f"{param}={value}"
                    if param_key in self.param_weights:
                        score += self.param_weights[param_key]
                param_scores.append(score)
            
            if param_scores:
                avg_score = sum(param_scores) / len(param_scores)
                quality_bonus = 1.0 + min(avg_score, 0.5)  # Cap bonus at +50%
        
        # Combine factors to compute confidence
        confidence = vote_confidence * consistency_factor * anomaly_penalty * quality_bonus
        
        return best_group, min(confidence, 1.0)  # Clamp to [0, 1]
        
    def _update_voting_history(self, success: bool, confidence: float, group: Optional[Dict] = None):
        """
        Update the voting history.

        Args:
            success: Whether the vote resulted in success
            confidence: Confidence score for the vote
            group: Parameter group associated with the vote
        """
        # Record the latest voting outcome
        self.voting_history.append({
            "success": success,
            "confidence": confidence,
            "timestamp": time.time()
        })
        
        # Keep history bounded
        if len(self.voting_history) > 10:
            self.voting_history = self.voting_history[-10:]
        
        # Update the rolling success rate
        recent_history = self.voting_history[-5:] if len(self.voting_history) >= 5 else self.voting_history
        self.success_rate = sum(1 for h in recent_history if h["success"]) / len(recent_history)
        
        # Update parameter weights for successful runs
        if success and group and "params" in group:
            for params in group["params"]:
                for param, value in params.items():
                    param_key = f"{param}={value}"
                    if param_key not in self.param_weights:
                        self.param_weights[param_key] = 0
                    
                    # Increase weight for successful parameters
                    self.param_weights[param_key] += 0.1
                    # Limit maximum weight
                    self.param_weights[param_key] = min(self.param_weights[param_key], 1.0)
    
    def _adjust_vote_count(self, base_votes: int) -> int:
        """
        Adaptively adjust the number of votes based on historical performance.

        Args:
            base_votes: Baseline number of votes

        Returns:
            Adjusted vote count
        """
        # Reduce vote count when success rate is high
        if self.success_rate > 0.8 and base_votes > 2:
            return base_votes - 1
        # Increase vote count when success rate is low
        elif self.success_rate < 0.4 and base_votes < 5:
            return base_votes + 1
        # Otherwise keep it unchanged
        return base_votes
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """
        Retrieve runtime voting performance statistics.

        Returns:
            Dict[str, Any]: Aggregated performance data
        """
        stats = {
            "success_rate": self.success_rate,
            "votes_history": len(self.voting_history),
            "confidence_avg": sum(h["confidence"] for h in self.voting_history) / max(len(self.voting_history), 1),
            "top_params": sorted(self.param_weights.items(), key=lambda x: x[1], reverse=True)[:5]
        }
        
        # Render the performance panel
        from rich.panel import Panel
        panel = Panel(
            f"Success rate: {stats['success_rate']:.2f}\n" +
            f"Average confidence: {stats['confidence_avg']:.2f}\n" +
            f"Votes recorded: {stats['votes_history']}\n" +
            "Most effective parameters:\n" + 
            "\n".join([f"  {k}: {v:.2f}" for k, v in stats["top_params"]]),
            title="Voting Performance",
            border_style="cyan"
        )
        self.console.print(panel)
        
        return stats
    
    def execute_sqlmap_instruction(self, sqlmap_command=None, instruction=None, task_node=None, enable_waf_agent=False,
                                   sqlmap_instruction=None, param=None, task_tree=None, param_node_id=None,
                                   workflow_context=None):
        """
        Execute a SQLMap command, optionally invoking the WAF agent for bypass support.
        
        Args:
            sqlmap_command: SQLMap command string (if already available)
            instruction: Instruction text that may contain a SQLMap command
            task_node: Optional task-tree node for tracking
            enable_waf_agent: Whether WAF agent support is enabled
            sqlmap_instruction: SQLMap command passed directly
            param: Parameter metadata
            task_tree: Optional task tree instance
            param_node_id: Optional parameter node identifier
            workflow_context: Shared workflow metadata
            
        Returns:
            bool: True when injection succeeds, False otherwise
        """
        # Track workflow context
        workflow_context = workflow_context or {}
        param_name_clean = None
        if param and isinstance(param, str):
            param_name_clean = param.split('(')[0].strip()
        elif instruction and isinstance(instruction, str):
            param_name_clean = instruction.split('(')[0].strip()

        tree = task_tree if task_tree else None
        command_node_id = workflow_context.get("command_node_id")
        if tree and command_node_id:
            tree.update_node_status(command_node_id, NodeStatus.IN_PROGRESS)
            tree.render_to_console()
        elif tree and param_node_id:
            command_node_id = str(uuid.uuid4())
            tree.add_node(
                id=command_node_id,
                name="SQLmap Generation & Validation",
                description="VoteAgent command generation & hallucination check",
                node_type=NodeType.INJECTION_METHOD,
                status=NodeStatus.IN_PROGRESS,
                parent_id=param_node_id,
                metadata={"command": sqlmap_command or sqlmap_instruction, "source": "VoteAgent"}
            )
            tree.render_to_console()
            workflow_context["command_node_id"] = command_node_id

        tamper_scripts = workflow_context.get("tamper_scripts") or []
        tamper_source = workflow_context.get("tamper_source")
        waf_pruned = bool(tamper_scripts and tamper_source == "VoteAgent")
        if tree and command_node_id and waf_pruned and not workflow_context.get("waf_node_id"):
            waf_node_id = str(uuid.uuid4())
            tree.add_node(
                id=waf_node_id,
                name="WAFAgent",
                description="Skipped (tamper already selected by VoteAgent)",
                node_type=NodeType.WAF_BYPASS,
                status=NodeStatus.PRUNED,
                parent_id=command_node_id,
                metadata={"tamper": ", ".join(tamper_scripts)}
            )
            tree.render_to_console()
            workflow_context["waf_node_id"] = waf_node_id

        # Prefer the provided SQLMap instruction when available
        if sqlmap_instruction:
            sqlmap_command = sqlmap_instruction
            
        # Extract the command from the instruction when needed
        if not sqlmap_command and instruction and isinstance(instruction, str):
            from tasks.extract_sqlmap_instruction import Extract_Instruction
            status, extracted_command = Extract_Instruction(instruction)
            if status:
                sqlmap_command = extracted_command
            else:
                self.console.print("[bold red]Unable to extract a valid SQLMap command from the instruction[/]")
                return False
            
        # Bail out when no command can be determined
        if not sqlmap_command:
            self.console.print("[bold red]No valid SQLMap command supplied[/]")
            return False
            
        # Display the command to be executed
        self.console.print(f"[Execute]: {sqlmap_command}", style="bold green")
        
        # Prepare WAF agent state
        waf_agent = None
        waf_runtime = 0
        waf_agent_executed = False  # Track whether the WAF agent runs
        original_command = sqlmap_command  # Keep a copy of the original command
        
        # Add an injection-method node when using the task tree
        injection_method_id = None
        if task_node and task_node.id:
            injection_method_id = str(uuid.uuid4())
            task_node.add_node(
                id=injection_method_id,
                name=f"Injection Method for {instruction[:instruction.find('(')] if instruction and '(' in instruction else instruction}",
                description="Generated SQLmap command",
                node_type=NodeType.INJECTION_METHOD,
                status=NodeStatus.IN_PROGRESS,
                parent_id=task_node.id,
                metadata={"command": sqlmap_command}
            )
            task_node.render_to_console()

        # Check for batch mode first
        if hasattr(self, 'batch') and self.batch:
            # Automatically execute in batch mode
            self.console.print("[bold yellow]Batch mode: [/][bold green]Automatically executing SQLMap command[/]")
            execute_choice = 1  # Default: execute
        else:
            # Ask the user whether to execute the command
            from utils.prompt_select import prompt_select
            self.console.print("\n[bold cyan]Execute the SQLMap command?[/]")
            execute_choice = prompt_select(
                title="(Press Enter to choose, Shift+Right Arrow to submit)", 
                values=[
                    (1, "Yes, execute the command"),
                    (2, "No, skip execution")
                ]
            )
        
        if execute_choice == 2:
            self.console.print("[bold yellow]Command execution skipped[/]")
            # Update task tree node status
            if task_node and injection_method_id:
                task_node.update_node_status(injection_method_id, NodeStatus.SKIPPED)
                task_node.render_to_console()
            return False
        
        # Execute the initial command; SQLMap runtime counts toward agent timing
        with self.console.status("[bold blue] Sqlmap Test Running...") as status:
            output = os_execution(self.console, sqlmap_command)
            self.log_conversation("sqlmap_output", output)
        
        # Evaluate execution results
        injection_success, injectable = result_determination(output)
        
        # Record the end time before WAFAgent starts
        import time
        import datetime  # For human-readable timestamps
        self.end_time = time.time()
        
        # When injection fails and WAF support is enabled, wrap up VoteAgent before launching WAFAgent
        if not injection_success and (hasattr(self, 'use_waf') and self.use_waf) and not waf_pruned:
            # Mark VoteAgent as completed and output timing
            runtime = self.mark_as_completed()  # Direct call to completion helper
            
            # Provide detailed VoteAgent completion information
            self.console.print(f"[bold green]✓ VoteAgent finished; runtime: {runtime:.2f}s[/bold green]")
            self.console.print(f"[bold blue]===== VoteAgent Completed =====[/]")
            
            # Emit parent-level timing details when available
            if hasattr(self, 'parent') and hasattr(self.parent, 'vote_url_runtime') and hasattr(self.parent, 'vote_runtime'):
                self.console.print(f"[bold cyan]VoteAgent runtime for current URL: {self.parent.vote_url_runtime:.2f}s[/]")
                self.console.print(f"[bold cyan]VoteAgent cumulative runtime: {self.parent.vote_runtime:.2f}s[/]")
            
            # Start WAFAgent timing if the parent tracks it
            if hasattr(self, 'parent') and hasattr(self.parent, 'waf_start_time'):
                self.parent.waf_start_time = time.time()  # Record start time
            
            # Announce WAFAgent launch
            self.console.print("[bold magenta]===== Starting Tamper Agent (WAFAgent) =====[/]")
            waf_node_id = workflow_context.get("waf_node_id")
            if tree and command_node_id and not waf_node_id:
                waf_node_id = str(uuid.uuid4())
                tree.add_node(
                    id=waf_node_id,
                    name="WAFAgent Enhance",
                    description="Analyzing WAF defenses and generating tamper scripts",
                    node_type=NodeType.WAF_BYPASS,
                    status=NodeStatus.IN_PROGRESS,
                    parent_id=command_node_id,
                    metadata={}
                )
                tree.render_to_console()
                workflow_context["waf_node_id"] = waf_node_id
            
            
            # Display accumulated WAF runtime if available on the parent
            if hasattr(self, 'parent') and hasattr(self.parent, 'waf_url_runtime'):
                self.console.print(f"[bold cyan]Tamper agent runtime for current URL: {self.parent.waf_url_runtime:.2f}s[/]")
            
            # Log WAFAgent start time
            self.console.print(f"[bold green]🔑️ WAFAgent started at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/]")
            
            # Notify about the failure and the upcoming WAF attempt
            self.console.print("\n[bold yellow]Initial injection failed; attempting to enhance command with WAFAgent...[/]")
            
            # Snapshot VoteAgent token tracker state before WAFAgent runs
            from copy import deepcopy
            original_token_counts = None
            original_api_calls = None
            
            if hasattr(self, 'token_tracker'):
                original_token_counts = deepcopy(self.token_tracker.token_counts) if self.token_tracker.token_counts else None
                original_api_calls = self.token_tracker.api_calls
            
            try:
                # Import and instantiate WAFAgent
                from waf_agent import WAFAgent
                from utils.token_tracker import global_token_tracker
                
                # Instantiate WAFAgent without altering VoteAgent end_time
                waf_agent = WAFAgent(
                    llm=self.model, 
                    verbose=True
                )
                
                # Start WAFAgent timer immediately to avoid duplicate starts
                waf_agent.start_timing()
                
                # Store the WAFAgent instance for broader access
                self.waf_agent = waf_agent
                
                # Register WAFAgent with the global token tracker if supported
                if hasattr(global_token_tracker, 'register_agent_tracker'):
                    global_token_tracker.register_agent_tracker("WAFAgent", waf_agent.token_tracker)
                    print("Registered WAFAgent token tracker with global tracker")
                
                # Extract parameter name for logging
                param_name = None
                
                # Prefer the param argument
                if param and isinstance(param, str):
                    param_name = param.split('(')[0] if '(' in param else param
                # Fallback to instruction when param is unavailable
                elif instruction and isinstance(instruction, str):
                    param_name = instruction.split('(')[0] if '(' in instruction else instruction
                
                self.console.print(f"[dim]Parameter name: {param_name if param_name else 'unknown'}[/]")
                
                # Process the command using the standalone WAFAgent helper
                # Pass batch mode and console for consistent behaviour
                if sqlmap_command:  # Ensure a command exists
                    enhanced_command = waf_agent.process_sqlmap_command_standalone(
                        sqlmap_command=sqlmap_command, 
                        param_name=param_name,
                        batch_mode=self.batch if hasattr(self, 'batch') else False,
                        console=self.console
                    )
                    
                    # Use the enhanced command when modifications are suggested
                    if enhanced_command and enhanced_command != sqlmap_command:
                        self.console.print(f"[bold green]Original command: [/]{sqlmap_command}")
                        self.console.print(f"[bold green]Enhanced command: [/]{enhanced_command}")
                        sqlmap_command = enhanced_command
                        
                        # Re-run injection testing with the enhanced command
                        self.console.print("[bold cyan]Running injection test with enhanced command...[/]")
                        with self.console.status("[bold blue] Enhanced Sqlmap Test Running...") as status:
                            enhanced_output = os_execution(self.console, sqlmap_command)
                            self.log_conversation("enhanced_sqlmap_output", enhanced_output)
                        
                        # Evaluate the enhanced command output
                        enhanced_injection_success, enhanced_injectable = result_determination(enhanced_output)
                        
                        # Update the injection result state
                        if enhanced_injection_success:
                            injection_success = enhanced_injection_success
                            injectable = enhanced_injectable
                            output = enhanced_output
                            self.console.print("[bold green]✅ Injection succeeded with enhanced command![/]")
                        else:
                            self.console.print("[bold yellow]Enhanced command injection also failed[/]")
                else:
                    self.console.print("[bold yellow]No valid SQLMap command available for WAFAgent[/]")
                    
                # Mark WAFAgent as finished; runtime now includes SQLMap execution
                waf_runtime = waf_agent.mark_as_completed()
                waf_agent_executed = True  # Note that WAFAgent executed
                
                # Restore the VoteAgent token tracker so WAFAgent usage is not double-counted
                if hasattr(self, 'token_tracker') and original_token_counts is not None:
                    self.token_tracker.token_counts = original_token_counts
                    self.token_tracker.api_calls = original_api_calls
                
            except Exception as e:
                self.console.print(f"[bold red]Error during tamper analysis: {str(e)}[/]")
                self.console.print("[bold yellow]Continuing with results from the original command[/]")
                import traceback
                self.console.print(traceback.format_exc(), style="dim red")
        if not injection_success and waf_pruned:
            self.console.print("[bold yellow]Tamper flow already handled by VoteAgent; WAFAgent skipped[/]")
        
        # After SQLMap execution, store injection information
        self.injection_results = getattr(self, 'injection_results', {})
        
        # Ensure the result key is string-based
        result_key = param if param else (instruction if instruction else "unknown_param")
        if not isinstance(result_key, str):
            result_key = str(result_key) if result_key is not None else "unknown_param"
            
        self.injection_results[result_key] = {
            'command': sqlmap_command,  # Final command used
            'original_command': original_command,  # Original command
            'output': output,
            'success': injection_success,
            'injectable': injectable,
            'waf_used': waf_agent_executed,  # Whether WAFAgent executed
            'waf_runtime': waf_runtime if waf_agent_executed else 0  # WAFAgent runtime
        }
        
        # Update task-tree nodes to reflect final status
        if task_node:
            if injection_success:
                # Extract parameter name for display
                param_name = instruction[:instruction.find("(")] if "(" in instruction else instruction
                # Normalize parameter name for comparisons
                param_name_normalized = param_name.strip().lower()
                
                # Announce successful injection
                self.console.print(f"\n[bold green]✅ Parameter '{param_name}' injected successfully![/]")
                self.console.print(f"[bold cyan]Injection type: {injectable if injectable else 'unknown'}[/]\n")
                
                # Determine whether we already have the correct task node
                if task_node.id:
                    node = task_node.nodes.get(task_node.id)
                    if node:
                        # Use the provided node when it is valid
                        task_node.update_node_status(task_node.id, NodeStatus.COMPLETED)
                        node.name = f"✅ Injection succeeded: {node.name}"
                        node.metadata["success"] = True
                        node.metadata["injectable"] = injectable
                        node.description = f"Injection succeeded! Type: {node.metadata.get('type', 'Unknown')}, Priority: High"
                        success_node_found = True
                else:
                    # Locate the matching node by name
                    success_node_found = False
                    
                    # List parameter nodes for debugging
                    self.console.print("[dim]Parameter nodes in task tree:[/]")
                    for node_id, node in list(task_node.nodes.items()):
                        if node.node_type == NodeType.INJECTION_POINT:
                            node_param = node.metadata.get("parameter", "")
                            node_type = node.metadata.get("type", "")
                            self.console.print(f"[dim]  - Node: '{node_param}', Type: {node_type}[/]")
                    
                    # Try to match the successful parameter node
                    for node_id, node in list(task_node.nodes.items()):
                        if node.node_type == NodeType.INJECTION_POINT:
                            # Normalize the node parameter name
                            node_param = node.metadata.get("parameter", "").strip().lower()
                            
                            # Evaluate possible match scenarios
                            is_match = False
                            match_reason = ""
                            
                            # Exact match
                            if node_param == param_name_normalized:
                                is_match = True
                                match_reason = "exact match"
                            # Partial match
                            elif node_param in param_name_normalized or param_name_normalized in node_param:
                                is_match = True
                                match_reason = "partial match"
                            # Name contains match
                            elif len(node_param) > 0 and len(param_name_normalized) > 0 and node_param[0] == param_name_normalized[0]:
                                if node.name and param_name_normalized in node.name.lower():
                                    is_match = True
                                    match_reason = "name contains match"
                            
                            # Update the matching node
                            if is_match:
                                self.console.print(f"\n[bold green]Matched parameter node: '{node_param}' ({match_reason})[/]")
                                task_node.update_node_status(node_id, NodeStatus.COMPLETED)
                                node.name = f"✅ Injection succeeded: {node.name}"
                                node.metadata["success"] = True
                                node.metadata["injectable"] = injectable
                                node.description = f"Injection succeeded! Type: {node.metadata.get('type', 'Unknown')}, Priority: High"
                                task_node.id = node_id  # Update parameter node reference
                                success_node_found = True
                                break
                    
                    # Warn if no matching node could be found
                    if not success_node_found:
                        self.console.print(f"\n[bold yellow]Warning: Injection succeeded but no parameter node matched '{param_name}'[/]")
                
                # Mark the injection-method node as completed
                if injection_method_id:
                    task_node.update_node_status(injection_method_id, NodeStatus.COMPLETED)
                    method_node = task_node.nodes.get(injection_method_id)
                    if method_node:
                        method_node.name = f"✅ Success: {method_node.name}"
                
                # Skip remaining parameter nodes
                for node_id, node in list(task_node.nodes.items()):
                    if (node.node_type == NodeType.INJECTION_POINT and 
                        not node.metadata.get("success", False) and
                        node.status != NodeStatus.COMPLETED):
                        task_node.update_node_status(node_id, NodeStatus.SKIPPED)
                        node.description = "Skipped (another parameter succeeded)"
            else:
                # Flag the method node as failed
                if injection_method_id:
                    task_node.update_node_status(injection_method_id, NodeStatus.FAILED)
                    
                # Notify that this parameter failed to inject
                param_name = instruction[:instruction.find("(")] if "(" in instruction else instruction
                self.console.print(f"[bold yellow]Parameter '{param_name}' did not inject successfully[/]")
            
            # Re-render the task tree to reflect updates
            task_node.render_to_console()
            
        if tree and command_node_id:
            tree.update_node_status(
                command_node_id,
                NodeStatus.COMPLETED if injection_success else NodeStatus.FAILED
            )
            tree.render_to_console()
        if tree and workflow_context.get("waf_node_id") and not waf_pruned:
            tree.update_node_status(
                workflow_context["waf_node_id"],
                NodeStatus.COMPLETED if injection_success else NodeStatus.FAILED
            )
            tree.render_to_console()

        return injection_success
    
    def extract_injection_details(self, result):
        """
        Extract detailed injection-point information from SQLMap output.
        
        Args:
            result: Raw SQLMap output
            
        Returns:
            str: Formatted injection details
        """
        injection_details = ""
        # Identify blocks containing Parameter, Type, Title, and Payload fields
        lines = result.split('\n')
        in_injection_block = False
        current_block = []
        
        for line in lines:
            # Detect the start of a new injection block
            if "Parameter:" in line and not line.strip().startswith("#"):
                # Flush previous block if present
                if in_injection_block and current_block:
                    injection_details += '\n'.join(current_block) + '\n\n'
                    current_block = []
                
                in_injection_block = True
                current_block.append(line.strip())
            # Continue collecting the current block
            elif in_injection_block and any(x in line for x in ["Type:", "Title:", "Payload:", "available databases"]):
                current_block.append(line.strip())
            # Preserve blank lines inside the block
            elif in_injection_block and line.strip() == "":
                current_block.append("")
            # Include additional injection-related lines
            elif in_injection_block and (line.strip().startswith('[') or "---" in line):
                current_block.append(line.strip())
        
        # Append the last block if captured
        if in_injection_block and current_block:
            injection_details += '\n'.join(current_block)
        
        return injection_details
    
    def input_handler(self) -> str:
        """
        Handle user input options for the interactive workflow.
        
        Returns:
            str: Action keyword selected by the user
        """
        request_option = main_task_entry().strip()
        self.log_conversation("user", request_option)

        if request_option == "help":
            print(mainTaskCompleter().task_details)
            response = "continue"

        elif request_option == "quit":
            self.console.print("Thank you for using SQLiPecker!", style="bold green")
            response = "quit"

        elif request_option == "skip":
            self.console.print("Skip this process", style="bold green")
            response = "skip"
            
        elif request_option == "next":
            self.console.print("Go next", style="bold green")
            response = "next"
            
        elif request_option == "add":
            response = "add"
            
        elif request_option == "discuss":
            response = "discuss"
            
        else:
            self.console.print("Please key in the correct options.", style="bold red")
            response = "continue"
            
        return response 

    # Methods integrated from the EnhancedVote module
    
    def _extract_sqlmap_params(self, instruction: str) -> Dict[str, str]:
        """
        Extract SQLMap parameters into a dictionary.

        Args:
            instruction: SQLMap command string

        Returns:
            Dict[str, str]: Parsed parameters
        """
        params = {}
        # Extract target URL
        if "-u " in instruction:
            url = re.search(r'-u\s+["\']?(.*?)["\']?(?:\s+-|$)', instruction)
            if url:
                params["url"] = url.group(1)

        # Parameter matching patterns
        param_patterns = {
            "p": r'-p\s+["\']?(.*?)["\']?(?:\s+-|$)',
            "level": r'--level=(\d+)',
            "risk": r'--risk=(\d+)',
            "threads": r'--threads=(\d+)',
            "method": r'--method=(\w+)',
            "data": r'--data=["\']?(.*?)["\']?(?:\s+-|$)',
            "waf": r'--waf=["\']?(.*?)["\']?(?:\s+-|$)',
            "random-agent": r'--random-agent',
            "batch": r'--batch',
            "flush-session": r'--flush-session'
        }

        for name, pattern in param_patterns.items():
            match = re.search(pattern, instruction)
            if match:
                params[name] = match.group(1) if len(match.groups()) > 0 else "True"

        return params

    def _normalize_response(self, text: str) -> str:
        """
        Normalize a text response by collapsing whitespace and lowercasing.
        
        Args:
            text: Original response text
        
        Returns:
            str: Normalized response
        """
        text = re.sub(r'\s+', ' ', text.strip())  # Collapse whitespace
        return text.lower()
        
    def _group_responses(self, responses: List[str], context: Optional[str] = None) -> Dict[str, Dict]:
        """
        Group responses by their extracted parameter sets.

        Args:
            responses: List of raw responses
            context: Optional context string

        Returns:
            Dict[str, Dict]: Grouped response metadata
        """
        param_groups = {}
        
        # Collect features for anomaly detection
        param_features = []
        
        for resp in responses:
            try:
                status, instruction = Extract_Instruction(resp)
                if status:
                    # Extract parameters and apply weights
                    params = self._extract_sqlmap_params(instruction)
                    weighted_params = self._apply_param_weights(params)
                    
                    # Build a grouping key
                    key = "|".join(sorted(f"{k}={v}" for k, v in weighted_params.items()))
                    
                    # Collect features for anomaly detection
                    param_features.append(set(params.keys()))
                else:
                    # Handle non-command responses
                    key = f"TEXT:{self._normalize_response(resp)[:50]}..."
            except Exception as e:
                key = f"ERROR:{str(e)[:50]}"

            if key not in param_groups:
                param_groups[key] = {"count": 0, "examples": [], "raw": [], "params": []}
            param_groups[key]["count"] += 1
            param_groups[key]["examples"].append(instruction if status else resp[:100] + "...")
            param_groups[key]["raw"].append(resp)
            if status:
                param_groups[key]["params"].append(params)
        
        # Run anomaly detection when enough samples exist
        if len(param_features) >= 3:
            self._detect_anomalies(param_groups, param_features)
            
        return param_groups
    
    def _apply_param_weights(self, params: Dict[str, str]) -> Dict[str, str]:
        """
        Apply learned parameter weights.

        Args:
            params: Original parameter dictionary

        Returns:
            Dict[str, str]: Weighted parameter dictionary
        """
        # Work on a copy to avoid mutating the original
        weighted = params.copy()
        
        # We do not alter parameters yet; this hook is for future weighting logic
        for param, value in params.items():
            param_key = f"{param}={value}"
            if param_key in self.param_weights:
                pass
                
        return weighted

    def _detect_anomalies(self, param_groups: Dict[str, Dict], param_features: List[set]):
        """
        Identify anomalous parameter combinations.
        
        Args:
            param_groups: Grouped response information
            param_features: Parameter feature sets
        """
        # Simple heuristic: compare variance among parameter sets
        if not param_features:
            return
            
        try:
            import numpy as np
            
            # Compute average Jaccard similarity for each feature set
            similarities = []
            for i, feat_set in enumerate(param_features):
                other_sets = param_features[:i] + param_features[i+1:]
                if not other_sets:
                    continue
                    
                avg_sim = np.mean([len(feat_set.intersection(other)) / len(feat_set.union(other)) 
                                for other in other_sets if other])
                similarities.append(avg_sim)
            
            # Flag anomalous groups
            if similarities:
                threshold = np.mean(similarities) - np.std(similarities)
                for i, sim in enumerate(similarities):
                    if sim < threshold:
                        # Locate and mark the corresponding group
                        for key, group in param_groups.items():
                            if i < len(group["raw"]) and group["raw"][i] in param_groups[key]["raw"]:
                                group["anomaly"] = True
                                self.console.print(f"[yellow]⚠ Detected anomalous parameter group: {key}[/]") 
        except Exception as e:
            self.console.print(f"[red]Error during anomaly detection: {str(e)}[/]") 

    def mark_as_completed(self):
        """Mark the VoteAgent task as completed and record timing."""
        import time
        import datetime
        if not self.is_completed:
            # Start timing if it was never initiated
            if not self.start_time:
                self.start_timing()
                
            # Capture end time
            self.end_time = time.time()
            self.is_completed = True
            
            # Accumulate runtime statistics
            runtime = self.end_time - self.start_time
            self.total_runtime += runtime
            
            self.console.print(f"[bold green]✅ VoteAgent finished at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/]")
            self.console.print(f"[bold green]VoteAgent runtime this session: {runtime:.2f}s[/]")
            self.console.print(f"[bold green]VoteAgent cumulative runtime: {self.total_runtime:.2f}s[/]")
            return runtime
        return self.end_time - self.start_time if self.end_time and self.start_time else 0
    
    def get_runtime(self):
        """Return the agent runtime, including SQLMap execution time."""
        import time
        if not self.start_time:
            return self.total_runtime  # If never started, return accumulated time
            
        if self.is_completed and self.end_time:
            return self.total_runtime  # Return cumulative runtime
            
        # Otherwise add the current session to the accumulated total
        current_time = time.time()
        current_session_time = current_time - self.start_time
        return self.total_runtime + current_session_time
