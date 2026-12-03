import re
import base64
import json
import requests
from typing import Dict, List, Tuple, Optional, Any, Union
import logging
from colorama import Fore, Style
import subprocess
import time
import datetime
from rich.console import Console

from langchain.schema import HumanMessage, SystemMessage
from langchain.prompts import ChatPromptTemplate

from prompts.tamper_prompt_class import TamperPrompt
from utils.llm_utils import get_completion_with_prompt
from utils.token_tracker import TokenTracker, estimate_tokens


class WAFAgent:
    """Intelligent Tamper script selection agent for detecting WAF and filters, and selecting appropriate WAF scripts for bypass."""
    
    def __init__(self, llm, verbose=True, token_tracker=None):
        """
        Initialize WAFAgent
        
        Args:
            llm: Large language model instance
            verbose: Whether to show detailed logs
            token_tracker: Optional external token tracker to avoid duplicate counting
        """
        self.llm = llm
        self.verbose = verbose
        self.prompts = TamperPrompt()
        self.logger = logging.getLogger("WAFAgent")
        
        # Get original model method to avoid using wrapped methods
        if hasattr(llm, '_original_model_send'):
            # If model is already wrapped, use original method directly
            self.original_llm_method = llm._original_model_send
        elif hasattr(llm, 'send_new_message'):
            # If model is not wrapped, save original method
            self.original_llm_method = llm.send_new_message
        else:
            # Cannot get appropriate method
            self.original_llm_method = None
        
        # Create own token tracker
        self.token_tracker = TokenTracker("WAFAgent")
        
        # Mark that this instance uses its own token tracker
        self.using_external_tracker = False
        
        # Register token tracker to global token tracker
        try:
            from utils.token_tracker import global_token_tracker
            if hasattr(global_token_tracker, 'register_agent_tracker'):
                global_token_tracker.register_agent_tracker("WAFAgent", self.token_tracker)
        except ImportError:
            pass
        
        # Common WAF script categories and corresponding encoding/protection mechanisms
        self.waf_categories = {
            "encoding": ["base64encode", "chardoubleencode", "charencode", "charunicodeencode", "unmagicquotes", "percentage"],
            "comment": ["space2comment", "space2plus", "space2randomblank"],
            "case_variation": ["randomcase"],
            "symbol_replacement": ["equaltolike", "symboliclogical", "apostrophemask"],
            "database_specific": ["space2mssqlblank", "space2mssqlhash", "space2mysql", "space2mysqlblank", "space2mysqldash"],
            "waf_bypass": ["between", "bluecoat", "versionedkeywords", "versionedmorekeywords", "modsecurityversioned", "modsecurityzeroversioned"]
        }
        
        # Initialize timing related variables
        
        # Initialize timing variables but don't start timing immediately
        self.start_time = None
        self.end_time = None
        self.total_runtime = 0  # Cumulative runtime for multiple call scenarios
        
        # Initialize console
        self.console = Console()
        
        # Task completion flag
        self.is_completed = False

    def start_timing(self):
        """Explicitly start WAFAgent timing, allowing manual start when needed"""
        if not self.start_time:  # Avoid duplicate start
            self.start_time = time.time()
            self.console.print(f"[bold cyan]🔑️ WAFAgent started at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/]")
        return self.start_time
        
    def reset_timing(self):
        """Reset timer for multiple call scenarios"""
        # If there was an incomplete timing before, add it to total runtime
        if self.start_time and not self.is_completed:
            current_time = time.time()
            elapsed = current_time - self.start_time
            self.total_runtime += elapsed
            self.console.print(f"[bold yellow]⚠️ WAFAgent timer reset, cumulative runtime: {self.total_runtime:.2f}s[/]")
        
        # Reset timing state
        self.start_time = None
        self.end_time = None
        self.is_completed = False
        return self.total_runtime
    
    def mark_as_completed(self, tokens_only=False):
        """
        Mark Tamper agent task as completed, record end time
        
        Args:
            tokens_only: If True, only record tokens without outputting completion info to avoid duplicate output
        """
        if not self.is_completed:
            # Ensure timing has started
            if not self.start_time:
                self.start_timing()
                
            # Set end time
            self.end_time = time.time()
            self.is_completed = True
            
            # Calculate this run time and add to total runtime
            runtime = self.end_time - self.start_time
            self.total_runtime += runtime
            
            # Only output completion info in non-tokens_only mode
            if not tokens_only:
                self.console.print(f"[bold green]✅ WAFAgent completed at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/]")
                self.console.print(f"[bold green]WAFAgent this run time: {runtime:.2f}s[/]")
                self.console.print(f"[bold green]WAFAgent cumulative runtime: {self.total_runtime:.2f}s[/]")
            
            # Ensure statistics are updated to global token tracker
            try:
                from utils.token_tracker import global_token_tracker
                if hasattr(global_token_tracker, 'get_agent_stats'):
                    # Force re-register token tracker to ensure latest data
                    global_token_tracker.register_agent_tracker("WAFAgent", self.token_tracker)
            except ImportError:
                pass
                
            return runtime
        return self.end_time - self.start_time if self.end_time and self.start_time else 0
    
    def get_runtime(self):
        """Get agent runtime, including SQLMap execution time"""
        if not self.start_time:
            return self.total_runtime  # If not started, return previously accumulated time
            
        if self.is_completed and self.end_time:
            return self.total_runtime  # Return cumulative runtime
            
        # When incomplete, return current runtime plus previously accumulated time
        current_time = time.time()
        current_session_time = current_time - self.start_time
        return self.total_runtime + current_session_time

    def get_completion_with_tracker(self, prompt, model):
        """
        Use custom method to call LLM and correctly track token usage
        
        Args:
            prompt: Prompt text
            model: Language model
            
        Returns:
            Model response
        """
        # Set current caller as WAFAgent
        if not hasattr(model, '_current_llm_owner'):
            model._current_llm_owner = None
            
        # Save original caller
        original_owner = model._current_llm_owner
        # Explicitly set to WAFAgent
        model._current_llm_owner = "WAFAgent"
        
        # Record call start time
        generation_start = time.time()
        
        # Call original model method directly, not through wrapper
        if self.original_llm_method:
            # Use original model method
            try:
                # Temporarily suppress standard output to avoid showing VoteAgent's token usage
                import sys, io
                old_stdout = sys.stdout
                new_stdout = io.StringIO()
                sys.stdout = new_stdout
                
                result = self.original_llm_method(prompt)
                
                # Restore standard output
                sys.stdout = old_stdout
            except Exception as e:
                # Ensure standard output is restored
                if 'old_stdout' in locals():
                    sys.stdout = old_stdout
                raise e
        else:
            # Fallback to standard call, but still suppress output
            try:
                import sys, io
                old_stdout = sys.stdout
                new_stdout = io.StringIO()
                sys.stdout = new_stdout
                
                result = model.send_new_message(prompt)
                
                # Restore standard output
                sys.stdout = old_stdout
            except Exception as e:
                # Ensure standard output is restored
                if 'old_stdout' in locals():
                    sys.stdout = old_stdout
                raise e
        
        # Calculate actual generation time
        generation_time = time.time() - generation_start
        
        # Ensure generation time has minimum value to avoid division by zero
        if generation_time < 0.001:
            generation_time = 0.001
        
        # Restore original owner identifier
        model._current_llm_owner = original_owner
        
        # Prefer API-returned actual token count, fallback to estimation if not available
        if hasattr(model, 'last_usage') and model.last_usage:
            input_tokens = model.last_usage.get("prompt_tokens", estimate_tokens(prompt))
            if isinstance(result, tuple):
                response = result[0]
            else:
                response = result
            output_tokens = model.last_usage.get("completion_tokens", estimate_tokens(response))
        else:
            # Fallback to estimation
            input_tokens = estimate_tokens(prompt)
            if isinstance(result, tuple):
                response = result[0]
            else:
                response = result
            output_tokens = estimate_tokens(response)
        
        # Record token usage to WAFAgent's tracker, passing generation time
        self.token_tracker.record_usage(input_tokens, output_tokens, generation_time)
        
        # Manually ensure global token tracker is updated
        try:
            from utils.token_tracker import global_token_tracker
            if hasattr(global_token_tracker, 'get_agent_stats'):
                # Force re-register token tracker to ensure latest data
                global_token_tracker.register_agent_tracker("WAFAgent", self.token_tracker)
        except ImportError:
            pass
        
        return response

    def log(self, message, color=None):
        """Output colored log"""
        if self.verbose:
            if color:
                print(f"{color}{message}{Style.RESET_ALL}")
            else:
                print(message)
        self.logger.info(message)

    def generate_test_payloads(self, url: str, param: str, param_type: str, method: str) -> List[str]:
        """
        Generate SQL injection payloads for testing WAF and filters
        
        Args:
            url: Target URL
            param: Parameter name
            param_type: Parameter type (GET, POST, COOKIE, etc.)
            method: HTTP method
            
        Returns:
            List of test payloads
        """
        self.log(f"Generating test payloads for parameter {param}...", Fore.YELLOW)
        
        prompt = self.prompts.tamper_test_payload.format(
            url=url,
            param=param,
            param_type=param_type,
            method=method
        )
        
        # Use custom method for LLM call
        response = self.get_completion_with_tracker(
            prompt=prompt,
            model=self.llm
        )
        
        # Parse returned payload list
        payloads = []
        for line in response.split('\n'):
            if '|' in line:
                payload = line.split('|')[0].strip()
                if payload:
                    payloads.append(payload)
                    
        self.log(f"Generated {len(payloads)} test payloads", Fore.GREEN)
        return payloads

    def test_payload(self, url: str, param: str, param_type: str, payload: str, method: str = "GET") -> dict:
        """
        Test a single payload and get response
        
        Args:
            url: Target URL
            param: Parameter name
            param_type: Parameter type (GET, POST, COOKIE, etc.)
            payload: Payload to test
            method: HTTP method
            
        Returns:
            Dictionary containing response information
        """
        self.log(f"Testing payload: {payload}", Fore.CYAN)
        
        try:
            if param_type.upper() == "GET":
                # Handle various URL formats
                if "?" in url:
                    # URL already contains query parameters
                    if f"{param}=" in url:
                        # Parameter exists, replace value
                        # Use safe replacement method to avoid regex issues
                        parts = url.split(f"{param}=")
                        if len(parts) >= 2:
                            # Find content after first parameter
                            after_param = parts[1]
                            # If there are other parameters after, only replace up to &
                            if "&" in after_param:
                                after_param = after_param.split("&", 1)
                                parts[1] = f"{payload}&{after_param[1]}"
                            else:
                                parts[1] = payload
                            new_url = f"{parts[0]}{param}={parts[1]}"
                        else:
                            new_url = url  # Parameter not found, keep original URL
                    else:
                        # Parameter doesn't exist, add parameter
                        new_url = f"{url}&{param}={payload}"
                else:
                    # URL doesn't contain query parameters, add ? and parameter
                    new_url = f"{url}?{param}={payload}"
                
                self.log(f"Test URL: {new_url}", Fore.CYAN)
                response = requests.get(new_url, timeout=10)
            
            elif param_type.upper() == "POST":
                data = {param: payload}
                response = requests.post(url, data=data, timeout=10)
            
            elif param_type.upper() == "COOKIE":
                cookies = {param: payload}
                response = requests.get(url, cookies=cookies, timeout=10)
            
            else:
                # Default to GET method, same URL handling logic as above
                if "?" in url:
                    if f"{param}=" in url:
                        # Parameter exists, use safe replacement method
                        parts = url.split(f"{param}=")
                        if len(parts) >= 2:
                            after_param = parts[1]
                            if "&" in after_param:
                                after_param = after_param.split("&", 1)
                                parts[1] = f"{payload}&{after_param[1]}"
                            else:
                                parts[1] = payload
                            new_url = f"{parts[0]}{param}={parts[1]}"
                        else:
                            new_url = url
                    else:
                        new_url = f"{url}&{param}={payload}"
                else:
                    new_url = f"{url}?{param}={payload}"
                
                self.log(f"Test URL: {new_url}", Fore.CYAN)
                response = requests.get(new_url, timeout=10)
            
            result = {
                "status_code": response.status_code,
                "content_length": len(response.content),
                "headers": dict(response.headers),
                "content": response.text[:5000]  # Limit content length
            }
            
            self.log(f"Response status code: {response.status_code}", Fore.GREEN)
            return result
            
        except Exception as e:
            self.log(f"Error testing payload: {str(e)}", Fore.RED)
            return {
                "status_code": 0,
                "content_length": 0,
                "headers": {},
                "content": f"ERROR: {str(e)}",
                "error": str(e)
            }

    def analyze_waf(self, url: str, param: str, test_responses: Dict[str, Any]) -> str:
        """
        Analyze test responses to detect if WAF or filters exist
        
        Args:
            url: Target URL
            param: Parameter name
            test_responses: Test responses for different payloads
            
        Returns:
            WAF analysis result
        """
        self.log("Analyzing WAF and filters...", Fore.YELLOW)
        
        # Extract key response information including status code, content, error info, etc.
        detailed_responses = {}
        for payload, resp in test_responses.items():
            # Check key information in response content
            content = resp.get("content", "")
            error_indicators = self.extract_error_indicators(content)
            
            detailed_responses[payload] = {
                "status_code": resp.get("status_code", 0),
                "content_length": resp.get("content_length", 0),
                "error_indicators": error_indicators,
                "headers": resp.get("headers", {}),
                # Extract first 2000 characters of response content as sample
                "content_sample": content[:2000] if content else ""
            }
        
        # Format test responses as string
        test_response_str = json.dumps(detailed_responses, indent=2)
        
        prompt = self.prompts.waf_detection.format(
            url=url,
            param=param,
            test_response=test_response_str
        )
        
        # Use custom method for LLM call
        response = self.get_completion_with_tracker(
            prompt=prompt,
            model=self.llm
        )
        
        self.log("WAF analysis completed", Fore.GREEN)
        return response
        
    def extract_error_indicators(self, content: str) -> Dict[str, bool]:
        """
        Extract SQL error indicators from response content
        
        Args:
            content: Response content
            
        Returns:
            Error indicators dictionary
        """
        indicators = {
            "sql_syntax_error": False,
            "mysql_error": False,
            "mssql_error": False,
            "oracle_error": False,
            "postgres_error": False,
            "waf_blocked": False,
            "forbidden": False,
            "input_validation": False
        }
        
        # Check SQL syntax errors
        sql_syntax_patterns = [
            r"syntax.*?error",
            r"unterminated.*?string",
            r"unclosed.*?quotation",
            r"SQL syntax",
            r"syntax to use near"
        ]
        for pattern in sql_syntax_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                indicators["sql_syntax_error"] = True
                break
                
        # Check MySQL errors
        mysql_patterns = [
            r"You have an error in your SQL syntax",
            r"MySQL server version",
            r"MySQL result index",
            r"The used SELECT statements have a different number of columns",
            r"Duplicate column name",
            r"Duplicate entry .* for key"
        ]
        for pattern in mysql_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                indicators["mysql_error"] = True
                break
                
        # Check MSSQL errors
        mssql_patterns = [
            r"Microsoft SQL Server",
            r"OLE DB Provider for SQL Server",
            r"Unclosed quotation mark after the character string",
            r"Incorrect syntax near",
            r"Line \d+: Incorrect syntax near"
        ]
        for pattern in mssql_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                indicators["mssql_error"] = True
                break
                
        # Check Oracle errors
        oracle_patterns = [
            r"Oracle.*?Error",
            r"ORA-\d+",
            r"PLS-\d+",
            r"quoted string not properly terminated"
        ]
        for pattern in oracle_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                indicators["oracle_error"] = True
                break
                
        # Check PostgreSQL errors
        postgres_patterns = [
            r"PostgreSQL.*?Error",
            r"ERROR:.*?LINE \d+",
            r"PG::[a-zA-Z]*?Error",
            r"ERROR \d+:"
        ]
        for pattern in postgres_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                indicators["postgres_error"] = True
                break
                
        # Check WAF blocking
        waf_patterns = [
            r"blocked",
            r"security",
            r"firewall",
            r"WAF",
            r"attack",
            r"violated",
            r"injection",
            r"protection"
        ]
        for pattern in waf_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                indicators["waf_blocked"] = True
                break
                
        # Check 403 Forbidden-like content
        forbidden_patterns = [
            r"forbidden",
            r"access.*?denied",
            r"don't have permission",
            r"403",
            r"not authorized"
        ]
        for pattern in forbidden_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                indicators["forbidden"] = True
                break
                
        # Check input validation messages
        validation_patterns = [
            r"invalid.*?input",
            r"validation.*?failed",
            r"invalid.*?character",
            r"expected.*?format"
        ]
        for pattern in validation_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                indicators["input_validation"] = True
                break
                
        return indicators

    def analyze_encoding(self, url: str, param: str, param_value: str, method: str, responses: Dict[str, Any]) -> str:
        """
        Analyze encoding methods that parameters might use
        
        Args:
            url: Target URL
            param: Parameter name
            param_value: Current parameter value
            method: HTTP method
            responses: Test responses
            
        Returns:
            Encoding analysis result
        """
        self.log(f"Analyzing encoding method for parameter {param}...", Fore.YELLOW)
        
        # Try to identify encoding method of parameter value
        encoding_info = self.detect_param_encoding(param_value)
        
        # Analyze encoding handling clues in responses
        for payload, resp in responses.items():
            content = resp.get("content", "")
            
            # Check various encoding handling features
            if "'" in payload and "\\'" in content:
                encoding_info["escape_quotes"] = True
                
            if "+" in payload and "%2B" in content:
                encoding_info["url_encoding"] = True
                
            if "<" in payload and "&lt;" in content:
                encoding_info["html_entity"] = True
        
        # Format responses and encoding info as string
        detailed_info = {
            "param_value": param_value,
            "encoding_detection": encoding_info,
            "sample_responses": {k: {"status": v.get("status_code", 0), 
                                    "content_sample": v.get("content", "")[:1000]} 
                                for k, v in responses.items() if "content" in v}
        }
        
        response_str = json.dumps(detailed_info, indent=2)
        
        prompt = self.prompts.encoding_detection.format(
            url=url,
            param=param,
            param_value=param_value,
            method=method,
            response=response_str
        )
        
        # Use custom method for LLM call
        response = self.get_completion_with_tracker(
            prompt=prompt,
            model=self.llm
        )
        
        self.log("Encoding analysis completed", Fore.GREEN)
        return response
    
    def detect_param_encoding(self, param_value: str) -> Dict[str, bool]:
        """
        Detect possible encoding types of parameter value
        
        Args:
            param_value: Parameter value
            
        Returns:
            Encoding type information dictionary
        """
        result = {
            "base64": False,
            "url_encoding": False,
            "hex_encoding": False,
            "unicode_encoding": False,
            "double_encoding": False,
            "gbk_encoding": False,
            "json_encoding": False,
            "html_entity": False,
            "escape_quotes": False
        }
        
        # Empty value check
        if not param_value:
            return result
        
        # Base64 encoding detection
        try:
            # Standard Base64 pattern: letters, numbers, +, /, length is multiple of 4, may have = at end
            if re.match(r'^[A-Za-z0-9+/]+={0,2}$', param_value) and len(param_value) % 4 == 0:
                # Try to decode
                decoded = base64.b64decode(param_value)
                # Check if decoded is printable ASCII
                if all(32 <= b <= 126 for b in decoded):
                    result["base64"] = True
        except:
            pass
            
        # URL encoding detection
        if "%" in param_value and re.search(r'%[0-9A-Fa-f]{2}', param_value):
            result["url_encoding"] = True
            
            # Check double encoding
            if re.search(r'%25[0-9A-Fa-f]{2}', param_value):
                result["double_encoding"] = True
                
        # Hexadecimal encoding detection
        if re.match(r'^(0x)?[0-9A-Fa-f]+$', param_value):
            result["hex_encoding"] = True
            
        # Unicode encoding detection
        if re.search(r'\\u[0-9A-Fa-f]{4}', param_value) or re.search(r'&#x[0-9A-Fa-f]+;', param_value):
            result["unicode_encoding"] = True
            
        # GBK wide-byte encoding possibility detection (simple check)
        if re.search(r'%[89A-Fa-f][0-9A-Fa-f]', param_value):
            result["gbk_encoding"] = True
            
        # JSON encoding detection
        if (param_value.startswith('{') and param_value.endswith('}')) or \
           (param_value.startswith('[') and param_value.endswith(']')):
            try:
                json.loads(param_value)
                result["json_encoding"] = True
            except:
                pass
                
        # HTML entity encoding detection
        if re.search(r'&[a-zA-Z]+;|&#\d+;', param_value):
            result["html_entity"] = True
            
        # Escaped quote detection
        if re.search(r'\\"|\\"', param_value):
            result["escape_quotes"] = True
            
        return result

    def select_waf_scripts(self, waf_analysis: str, encoding_analysis: str, param_type: str, 
                             tested_payloads: List[str], responses: Dict[str, Any]) -> List[str]:
        """
        Select appropriate WAF scripts based on analysis results
        
        Args:
            waf_analysis: WAF analysis result
            encoding_analysis: Encoding analysis result
            param_type: Parameter type
            tested_payloads: List of tested payloads
            responses: Corresponding responses
            
        Returns:
            Recommended WAF script list (returns only 1 best script)
        """
        self.log("Selecting appropriate WAF scripts...", Fore.YELLOW)
        
        # Extract key response features from each test result
        detailed_responses = {}
        for payload in tested_payloads:
            if payload in responses:
                resp = responses[payload]
                # Extract response content
                content = resp.get("content", "")
                # Get error indicators
                error_indicators = self.extract_error_indicators(content)
                
                detailed_responses[payload] = {
                    "status_code": resp.get("status_code", 0),
                    "content_length": resp.get("content_length", 0),
                    "headers": {k: v for k, v in resp.get("headers", {}).items() 
                               if k.lower() in ["server", "x-powered-by", "content-type"]},
                    "error_indicators": error_indicators,
                    # Extract snippets from response content, especially error messages
                    "content_snippets": self.extract_content_snippets(content)
                }
        
        # Format test responses as string to provide more context to LLM
        detailed_info = {
            "waf_analysis_summary": self.extract_summary(waf_analysis),
            "encoding_analysis_summary": self.extract_summary(encoding_analysis),
            "param_type": param_type,
            "tested_payloads": tested_payloads,
            "payload_responses": detailed_responses
        }
        
        responses_str = json.dumps(detailed_info, indent=2)
        
        prompt = self.prompts.tamper_selection.format(
            waf_analysis=waf_analysis,
            encoding_analysis=encoding_analysis,
            param_type=param_type,
            tested_payloads=json.dumps(tested_payloads, indent=2),
            responses=responses_str
        )
        
        # Use custom method for LLM call
        response = self.get_completion_with_tracker(
            prompt=prompt,
            model=self.llm
        )
        
        # Parse recommended WAF scripts (extract by format)
        waf_scripts = []
        
        # Try to parse numbered list in formatted response (e.g., "1. waf_name" format)
        numbered_waf_pattern = r'(?:^|\n)\s*\d+\.\s*([\w]+)(?:\s|$)'
        numbered_matches = re.findall(numbered_waf_pattern, response)
        if numbered_matches:
            self.log(f"Found priority-ordered WAF scripts: {numbered_matches}", Fore.GREEN)
            for script in numbered_matches:
                if script in [item for sublist in self.waf_categories.values() for item in sublist]:
                    waf_scripts.append(script)
                    break  # Only take first valid WAF script
            
            # If valid WAF scripts found, return first one directly
            if waf_scripts:
                self.log(f"Recommended WAF script: {waf_scripts[0]}", Fore.GREEN)
                return waf_scripts
        
        # Fallback method: extract script names from entire response
        pattern = r'\b(base64encode|chardoubleencode|charencode|charunicodeencode|unmagicquotes|percentage|space2comment|space2plus|space2randomblank|randomcase|equaltolike|symboliclogical|apostrophemask|space2mssqlblank|space2mssqlhash|space2mysql|space2mysqlblank|space2mysqldash|between|bluecoat|versionedkeywords|versionedmorekeywords|modsecurityversioned|modsecurityzeroversioned)\b'
        
        all_matches = re.findall(pattern, response)
        if all_matches:
            # Count frequency of each WAF, earlier and more frequent ones are more important
            waf_priority = {}
            for i, match in enumerate(all_matches):
                if match not in waf_priority:
                    # Prioritize earlier occurrences
                    waf_priority[match] = (1, i)
                else:
                    # Increase frequency, maintain original position
                    freq, pos = waf_priority[match]
                    waf_priority[match] = (freq + 1, pos)
            
            # Sort by frequency and position (higher frequency first, same frequency then earlier first)
            sorted_wafs = sorted(waf_priority.items(), key=lambda x: (-x[1][0], x[1][1]))
            # Only take first highest priority WAF script
            if sorted_wafs:
                waf_scripts = [sorted_wafs[0][0]]
        
        # If no scripts found, manually recommend basic scripts based on encoding and WAF analysis
        if not waf_scripts:
            self.log("Unable to extract WAF scripts from LLM response, trying rule-based recommendation", Fore.YELLOW)
            waf_scripts = self.fallback_waf_recommendation(waf_analysis, encoding_analysis)
        
        self.log(f"Recommended WAF scripts: {', '.join(waf_scripts)}", Fore.GREEN)
        return waf_scripts
        
    def extract_content_snippets(self, content: str, max_snippets: int = 3, max_length: int = 200) -> List[str]:
        """
        Extract key snippets from response content
        
        Args:
            content: Response content
            max_snippets: Maximum number of snippets
            max_length: Maximum length of each snippet
            
        Returns:
            List of snippets
        """
        if not content:
            return []
            
        snippets = []
        
        # Try to extract error messages
        error_patterns = [
            r"error[^\n\.]{3,200}", 
            r"exception[^\n\.]{3,200}",
            r"warning[^\n\.]{3,200}",
            r"fail(ed|ure)[^\n\.]{3,200}",
            r"invalid[^\n\.]{3,200}",
            r"syntax[^\n\.]{3,200}"
        ]
        
        for pattern in error_patterns:
            matches = re.finditer(pattern, content, re.IGNORECASE)
            for match in matches:
                if len(snippets) >= max_snippets:
                    break
                    
                snippet = match.group(0).strip()
                if len(snippet) > max_length:
                    snippet = snippet[:max_length] + "..."
                    
                if snippet not in snippets:
                    snippets.append(snippet)
        
        # If not enough snippets found, add beginning part of content
        if len(snippets) < max_snippets and len(content) > 0:
            start_snippet = content[:max_length].strip()
            if start_snippet and start_snippet not in snippets:
                snippets.append(start_snippet)
                
        return snippets
        
    def extract_summary(self, text: str, max_length: int = 200) -> str:
        """
        Extract summary from long text
        
        Args:
            text: Text content
            max_length: Maximum length
            
        Returns:
            Summary
        """
        if not text:
            return ""
            
        # Try to extract key sentences
        key_sentences = []
        sentences = re.split(r'[.!?]\s+', text)
        
        for sentence in sentences:
            # Find sentences containing keywords
            if re.search(r'recommended|suggest|detect|found|identified|conclusion|analysis|waf|filter|encoding|base64|url|hex|unicode|gbk', 
                        sentence, re.IGNORECASE):
                key_sentences.append(sentence.strip())
        
        # If no key sentences found, return first few sentences
        if not key_sentences and sentences:
            summary = " ".join(sentences[:2])
        else:
            summary = " ".join(key_sentences)
            
        # Limit length
        if len(summary) > max_length:
            summary = summary[:max_length] + "..."
            
        return summary
        
    def fallback_waf_recommendation(self, waf_analysis: str, encoding_analysis: str) -> List[str]:
        """
        Rule-based fallback WAF script recommendation
        
        Args:
            waf_analysis: WAF analysis result
            encoding_analysis: Encoding analysis result
            
        Returns:
            Recommended WAF script list (returns only 1 best script)
        """
        # Define weights for different categories for subsequent sorting
        category_weights = {
            "encoding": {
                "base64encode": 0,
                "chardoubleencode": 0,
                "charencode": 0,
                "charunicodeencode": 0,
                "unmagicquotes": 0,
            },
            "waf": {
                "space2comment": 0,
                "space2plus": 0,
                "space2randomblank": 0,
                "space2mssqlblank": 0,
                "space2mssqlhash": 0,
                "space2mysql": 0,
                "space2mysqlblank": 0,
                "space2mysqldash": 0,
                "randomcase": 0,
                "equaltolike": 0,
                "symboliclogical": 0,
                "apostrophemask": 0,
                "between": 0,
                "bluecoat": 0,
                "versionedkeywords": 0,
                "versionedmorekeywords": 0,
                "modsecurityversioned": 0,
                "modsecurityzeroversioned": 0
            }
        }
        
        # Set weights based on encoding analysis
        if "base64" in encoding_analysis.lower():
            category_weights["encoding"]["base64encode"] += 10
            
        if "url" in encoding_analysis.lower() or "urlencode" in encoding_analysis.lower():
            category_weights["encoding"]["chardoubleencode"] += 8
            
        if "hex" in encoding_analysis.lower():
            category_weights["encoding"]["charencode"] += 9
            
        if "unicode" in encoding_analysis.lower():
            category_weights["encoding"]["charunicodeencode"] += 7
            
        if "magic_quotes" in encoding_analysis.lower() or "addslashes" in encoding_analysis.lower() or "escape" in encoding_analysis.lower():
            category_weights["encoding"]["unmagicquotes"] += 10
            
        if "gbk" in encoding_analysis.lower() or "wide-byte" in encoding_analysis.lower():
            category_weights["encoding"]["unmagicquotes"] += 15  # Wide-byte injection has very high priority
            
        # Set weights based on WAF analysis
        # Space filtering detection
        if "spaces" in waf_analysis.lower() or "space" in waf_analysis.lower():
            if "mssql" in waf_analysis.lower():
                category_weights["waf"]["space2mssqlblank"] += 12
                category_weights["waf"]["space2mssqlhash"] += 10
            elif "mysql" in waf_analysis.lower():
                category_weights["waf"]["space2mysql"] += 12
                category_weights["waf"]["space2mysqlblank"] += 10
                category_weights["waf"]["space2mysqldash"] += 9
            else:
                category_weights["waf"]["space2comment"] += 8
                category_weights["waf"]["space2plus"] += 7
                category_weights["waf"]["space2randomblank"] += 6
                
        # Equal sign filtering detection
        if "equal" in waf_analysis.lower() or "equals" in waf_analysis.lower():
            category_weights["waf"]["equaltolike"] += 8
            
        # Logical operator filtering detection
        if "and" in waf_analysis.lower() or "or" in waf_analysis.lower() or "logical" in waf_analysis.lower():
            category_weights["waf"]["symboliclogical"] += 9
            
        # Quote filtering detection
        if "quote" in waf_analysis.lower() or "quotes" in waf_analysis.lower() or "single quote" in waf_analysis.lower() or "double quote" in waf_analysis.lower():
            category_weights["waf"]["apostrophemask"] += 10
            
        # WAF type-specific rules
        if "modsecurity" in waf_analysis.lower():
            category_weights["waf"]["modsecurityversioned"] += 15
            category_weights["waf"]["modsecurityzeroversioned"] += 13
            
        if "bluecoat" in waf_analysis.lower():
            category_weights["waf"]["bluecoat"] += 15
            
        if "case" in waf_analysis.lower() or "case-sensitive" in waf_analysis.lower():
            category_weights["waf"]["randomcase"] += 7
            
        # Merge and sort all WAF scripts
        all_wafs = []
        
        # Add encoding-type WAFs to list
        for waf, weight in category_weights["encoding"].items():
            if weight > 0:
                all_wafs.append((waf, weight))
                
        # Add WAF-type WAFs to list
        for waf, weight in category_weights["waf"].items():
            if weight > 0:
                all_wafs.append((waf, weight))
        
        # If no WAFs with weight > 0 found, add some basic scripts
        if not all_wafs:
            self.log("No specific WAF matches found, adding basic scripts", Fore.YELLOW)
            all_wafs = [
                ("unmagicquotes", 5),  # Wide-byte injection is common
                ("space2comment", 4),   # Space filtering is also common
                ("randomcase", 3)       # Case confusion is basically harmless
            ]
        
        # Sort by weight, higher weight first
        sorted_wafs = sorted(all_wafs, key=lambda x: -x[1])
        
        # Only take highest weight WAF script
        recommended_waf = sorted_wafs[0][0]
        
        # Record recommendation reason
        self.log(f"Rule-based recommended WAF script: {recommended_waf}", Fore.YELLOW)
        self.log(f"  - {recommended_waf}: weight {sorted_wafs[0][1]}", Fore.CYAN)
            
        return [recommended_waf]

    def test_parameter(self, url: str, param: str, param_type: str, method: str, param_value: str = "") -> List[str]:
        """
        Test a single parameter to detect if WAF scripts are needed
        
        Args:
            url: Target URL
            param: Parameter name
            param_type: Parameter type
            method: HTTP method
            param_value: Current parameter value
            
        Returns:
            Recommended WAF script list
        """
        self.log(f"Starting test for parameter {param}...", Fore.CYAN)
        
        # Validate parameter validity
        if not param:
            self.log("Parameter name is empty, cannot test", Fore.RED)
            return []
            
        # Ensure URL is valid
        if not url:
            self.log("URL is empty, cannot test", Fore.RED)
            return []
            
        # Use provided parameter type, default to GET if not specified
        if not param_type:
            param_type = "GET"
            self.log("Parameter type not specified, defaulting to GET", Fore.YELLOW)
        
        # 1. Generate test payloads
        test_payloads = self.generate_test_payloads(url, param, param_type, method)
        
        # 2. Test each payload and collect responses
        responses = {}
        for payload in test_payloads:
            response = self.test_payload(url, param, param_type, payload, method)
            responses[payload] = response
            
        # 3. Analyze WAF
        waf_analysis = self.analyze_waf(url, param, responses)
        
        # 4. Analyze encoding
        encoding_analysis = self.analyze_encoding(url, param, param_value, method, responses)
        
        # 5. Select WAF scripts
        waf_scripts = self.select_waf_scripts(
            waf_analysis, 
            encoding_analysis, 
            param_type, 
            test_payloads, 
            responses
        )
        
        self.log(f"Parameter {param} test completed", Fore.GREEN)
        return waf_scripts

    def integrate_waf_scripts_to_sqlmap_command(self, sqlmap_command: str, waf_scripts: List[str]) -> str:
        """
        Integrate WAF scripts into SQLMap command
        
        Args:
            sqlmap_command: Original SQLMap command
            waf_scripts: List of WAF scripts to add
            
        Returns:
            SQLMap command with integrated WAF scripts
        """
        self.log("Integrating WAF scripts into SQLMap command...", Fore.YELLOW)
        
        # If no recommended WAF scripts, return original command directly
        if not waf_scripts:
            return sqlmap_command
            
        # Check if command already has WAF parameter
        if "--tamper" in sqlmap_command:
            # Extract existing WAF value
            match = re.search(r'--tamper\s*=?\s*([^\s]+)', sqlmap_command)
            if match:
                existing_wafs = match.group(1).split(',')
                
                # Filter out already existing WAF scripts (avoid duplicates)
                new_wafs = [t for t in waf_scripts if t not in existing_wafs]
                
                # If no new WAF scripts to add, return original command directly
                if not new_wafs:
                    self.log("All recommended WAF scripts already exist in original command", Fore.GREEN)
                    return sqlmap_command
                
                # Add new WAF scripts to existing WAF parameter
                combined_wafs = f"{match.group(1)},{','.join(new_wafs)}"
                
                # Replace existing WAF parameter
                updated_command = re.sub(r'--tamper\s*=?\s*([^\s]+)', f"--tamper={combined_wafs}", sqlmap_command)
            else:
                # If format doesn't match, add new WAF parameter
                updated_command = f"{sqlmap_command} --tamper={','.join(waf_scripts)}"
        else:
            # Add new WAF parameter
            updated_command = f"{sqlmap_command} --tamper={','.join(waf_scripts)}"
            
        self.log(f"Updated SQLMap command: {updated_command}", Fore.GREEN)
        return updated_command
        
    def extract_param_info(self, sqlmap_command: str) -> Tuple[str, str, str, str]:
        """
        Extract parameter information from SQLMap command
        
        Args:
            sqlmap_command: SQLMap command
            
        Returns:
            (url, param, param_type, method)
        """
        # Extract URL
        url_match = re.search(r'-u\s+["\']?(http[s]?://[^\s"\']+)["\']?', sqlmap_command)
        url = url_match.group(1) if url_match else ""
        
        # Extract specified parameter (-p option)
        param = ""
        param_match = re.search(r'-p\s+["\']?([^\s"\']+)["\']?', sqlmap_command)
        if param_match:
            param = param_match.group(1)
        
        # If parameter not specified via -p, try to extract from URL
        if not param and url and "?" in url:
            # Extract first parameter from URL query string
            query_string = url.split("?", 1)[1]
            if "&" in query_string:
                first_param = query_string.split("&", 1)[0]
            else:
                first_param = query_string
                
            if "=" in first_param:
                param = first_param.split("=", 1)[0]
                self.log(f"Extracted parameter from URL: {param}", Fore.YELLOW)
            
        # Extract parameter type
        param_type = "GET"  # Default to GET
        if "--data=" in sqlmap_command or "-d " in sqlmap_command:
            param_type = "POST"
        elif "--cookie=" in sqlmap_command or "-c " in sqlmap_command:
            param_type = "COOKIE"
            
        # If URL has parameters and type not specifically specified, set to GET
        if not param_type and url and "?" in url:
            param_type = "GET"
            
        # Extract HTTP method
        method = "GET"  # Default to GET
        method_match = re.search(r'--method\s+["\']?([^\s"\']+)["\']?', sqlmap_command)
        if method_match:
            method = method_match.group(1)
        elif param_type == "POST":
            method = "POST"
            
        return (url, param, param_type, method)
        
    def enhance_sqlmap_command(self, sqlmap_command: str, param_name: str = None) -> str:
        """
        Enhance SQLMap command by adding appropriate WAF scripts
        
        Args:
            sqlmap_command: Original SQLMap command
            param_name: Parameter name (if provided, use it preferentially)
            
        Returns:
            Enhanced SQLMap command
        """
        self.log(f"Analyzing SQLMap command: {sqlmap_command}", Fore.CYAN)
        
        # Extract parameter information from command
        url, param, param_type, method = self.extract_param_info(sqlmap_command)
        
        # If parameter cannot be extracted from command but param_name is provided, use provided parameter name
        if (not param) and param_name:
            param = param_name
            self.log(f"Using provided parameter name: {param}", Fore.YELLOW)
        
        if not url:
            self.log("Cannot extract URL from SQLMap command", Fore.RED)
            return sqlmap_command
            
        if not param:
            self.log("Cannot determine parameter to test", Fore.RED)
            return sqlmap_command
            
        # Extract current parameter value (if any)
        param_value = ""
        if param_type == "GET" and f"{param}=" in url:
            param_value_match = re.search(f"{param}=([^&]*)", url)
            if param_value_match:
                param_value = param_value_match.group(1)
                
        # Test parameter and get recommended WAF scripts
        waf_scripts = self.test_parameter(url, param, param_type, method, param_value)
        
        # Integrate WAF scripts into SQLMap command
        enhanced_command = self.integrate_waf_scripts_to_sqlmap_command(sqlmap_command, waf_scripts)
        
        self.log("SQLMap command processing completed", Fore.GREEN)
        
        return enhanced_command
        
    def process_sqlmap_command(self, sqlmap_command: str, param_name: str = None) -> str:
        """
        Process SQLMap command, enhance command for better SQL injection testing
        
        Args:
            sqlmap_command: Original SQLMap command
            param_name: Parameter name (if provided, use it preferentially)
            
        Returns:
            Processed SQLMap command
        """
        self.log("Analyzing SQLMap command: " + sqlmap_command, Fore.CYAN)
        
        if not sqlmap_command or "sqlmap" not in sqlmap_command:
            self.log("Invalid SQLMap command", Fore.RED)
            return sqlmap_command
            
        try:
            # Enhance SQLMap command, pass parameter name
            enhanced_command = self.enhance_sqlmap_command(sqlmap_command, param_name)
            self.log("SQLMap command processing completed", Fore.GREEN)
            
            return enhanced_command
            
        except Exception as e:
            self.log(f"Error processing SQLMap command: {str(e)}", Fore.RED)
            import traceback
            self.log(traceback.format_exc(), Fore.RED)
            return sqlmap_command  # Return original command on error

    def process_sqlmap_command_standalone(self, sqlmap_command: str, param_name: str = None, batch_mode: bool = False, console = None) -> str:
        """
        Standalone version of SQLMap command processing, independent of VoteAgent. Suitable for direct calls.
        
        Args:
            sqlmap_command: Original SQLMap command
            param_name: Parameter name (if provided, use it preferentially)
            batch_mode: Whether to run in batch mode
            console: Optional rich console object for formatted output
            
        Returns:
            Processed SQLMap command
        """
        self.log("Starting SQLMap command processing...", Fore.CYAN)
        
        if not sqlmap_command or "sqlmap" not in sqlmap_command:
            self.log("Invalid SQLMap command", Fore.RED)
            return sqlmap_command
            
        try:
            # Enhance SQLMap command
            enhanced_command = self.enhance_sqlmap_command(sqlmap_command, param_name=param_name)
            
            # If command was modified (WAF scripts added), ask user if they want to accept
            if enhanced_command != sqlmap_command:
                # Use rich console output (if provided)
                if console:
                    console.print("\n[bold yellow]WAF scripts may be needed for bypass![/]")
                    console.print(f"[bold cyan]Original command:[/] {sqlmap_command}")
                    console.print(f"[bold green]Enhanced command:[/] {enhanced_command}")
                    
                    # Extract recommended WAF scripts
                    waf_match = re.search(r'--tamper[=\s]+([^\s]+)', enhanced_command)
                    if waf_match:
                        waf_script = waf_match.group(1)
                        console.print(f"\n[bold magenta]Recommended WAF scripts:[/]")
                        console.print(f"  [bold green]{waf_script}[/]")
                else:
                    # Use basic log output
                    self.log("\nWAF scripts may be needed for bypass!", Fore.YELLOW)
                    self.log(f"Original command: {sqlmap_command}", Fore.CYAN)
                    self.log(f"Enhanced command: {enhanced_command}", Fore.GREEN)
                    
                    # Extract recommended WAF scripts
                    waf_match = re.search(r'--tamper[=\s]+([^\s]+)', enhanced_command)
                    if waf_match:
                        waf_script = waf_match.group(1)
                        self.log(f"\nRecommended WAF scripts:", Fore.MAGENTA)
                        self.log(f"  {waf_script}", Fore.GREEN)
                
                # Check if in batch mode
                if batch_mode:
                    # In batch mode, use enhanced command (default choice)
                    if console:
                        console.print("[bold yellow]Batch mode: [/][bold cyan]Using enhanced command (default)[/]")
                    else:
                        self.log("Batch mode: Using enhanced command (default)", Fore.YELLOW)
                    # In batch mode, can choose whether to use enhanced command
                    # return sqlmap_command  # Use original command
                    return enhanced_command  # Can also choose to use enhanced command
                else:
                    # Non-batch mode, ask user if they want to accept recommendation
                    try:
                        from utils.prompt_select import prompt_select
                        if console:
                            console.print("\n[bold cyan]Use recommended WAF scripts?[/]")
                        else:
                            self.log("\nUse recommended WAF scripts?", Fore.CYAN)
                            
                        user_choice = prompt_select(
                            title="(press enter to select, shift+right arrow to submit)", 
                            values=[
                                (2, "Yes, use recommended WAF scripts"),
                                (1, "No, use original command (default)")
                            ]
                        )
                        
                        if user_choice == 2:
                            sqlmap_command = enhanced_command
                            if console:
                                console.print("[bold green]Enhanced command adopted[/]")
                            else:
                                self.log("Enhanced command adopted", Fore.GREEN)
                        else:
                            if console:
                                console.print("[bold yellow]Original command retained[/]")
                            else:
                                self.log("Original command retained", Fore.YELLOW)
                    except ImportError:
                        # If no prompt_select, use input
                        self.log("\nUse recommended WAF scripts? (y/N): ", Fore.CYAN)
                        choice = input().strip().lower()
                        if choice == 'y':
                            sqlmap_command = enhanced_command
                            self.log("Enhanced command adopted", Fore.GREEN)
                        else:
                            self.log("Original command retained", Fore.YELLOW)
            else:
                if console:
                    console.print("[bold cyan]No WAF scripts needed detected, using original command[/]")
                else:
                    self.log("No WAF scripts needed detected, using original command", Fore.CYAN)
                    
            self.log("SQLMap command processing completed", Fore.GREEN)
            
            return sqlmap_command
            
        except Exception as e:
            self.log(f"Error processing SQLMap command: {str(e)}", Fore.RED)
            import traceback
            self.log(traceback.format_exc(), Fore.RED)
            return sqlmap_command  # Return original command on error
            
    def execute_sqlmap_command(self, sqlmap_command: str, batch_mode: bool = False, console = None) -> Tuple[str, bool, str]:
        """
        Execute SQLMap command and analyze results (standalone method)
        
        Args:
            sqlmap_command: SQLMap command string
            batch_mode: Whether to run in batch mode
            console: Optional rich console object for formatted output
            
        Returns:
            Tuple[str, bool, str]: (command output, whether injection succeeded, injection type)
        """
        try:
            # Check if in batch mode
            if batch_mode:
                # In batch mode, automatically execute command
                if console:
                    console.print("[bold yellow]Batch mode: [/][bold green]Auto-executing SQLMap command[/]")
                else:
                    self.log("Batch mode: Auto-executing SQLMap command", Fore.YELLOW)
                execute_choice = True
            else:
                # Non-batch mode, ask user if they want to execute command
                try:
                    from utils.prompt_select import prompt_select
                    if console:
                        console.print("\n[bold cyan]Execute SQLMap command?[/]")
                    else:
                        self.log("\nExecute SQLMap command?", Fore.CYAN)
                        
                    user_choice = prompt_select(
                        title="(press enter to select, shift+right arrow to submit)", 
                        values=[
                            (1, "Yes, execute command"),
                            (2, "No, skip execution")
                        ]
                    )
                    execute_choice = (user_choice == 1)
                except ImportError:
                    # If no prompt_select, use input
                    self.log("\nExecute SQLMap command? (Y/n): ", Fore.CYAN)
                    choice = input().strip().lower()
                    execute_choice = (choice != 'n')
            
            if not execute_choice:
                if console:
                    console.print("[bold yellow]Command execution skipped[/]")
                else:
                    self.log("Command execution skipped", Fore.YELLOW)
                return "", False, ""
            
            # Execute command - SQLMap execution time directly counted in agent runtime
            if console:
                with console.status("[bold blue] Sqlmap Test Running...") as status:
                    output = self._os_execution(console, sqlmap_command)
            else:
                self.log("Executing SQLMap command...", Fore.BLUE)
                output = self._os_execution(None, sqlmap_command)
            
            # Analyze results
            injection_success, injectable = self._result_determination(output)
            
            return output, injection_success, injectable
            
        except Exception as e:
            error_msg = f"Error executing SQLMap command: {str(e)}"
            if console:
                console.print(f"[bold red]{error_msg}[/]")
            else:
                self.log(error_msg, Fore.RED)
            import traceback
            tb = traceback.format_exc()
            if console:
                console.print(tb, style="dim red")
            else:
                self.log(tb, Fore.RED)
            return "", False, ""
            
    def _os_execution(self, console, command: str) -> str:
        """
        Helper method to execute system commands
        
        Args:
            console: Rich Console object, optional
            command: Command to execute
            
        Returns:
            str: Command output
        """
        import subprocess
        import platform
        import time
        
        try:
            start_time = time.time()
            
            # Determine operating system
            system = platform.system()
            
            if system == 'Windows':
                # Windows platform
                process = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    shell=True,
                    universal_newlines=True
                )
            else:
                # Unix/Linux/Mac platform
                process = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    shell=True,
                    universal_newlines=True,
                    executable='/bin/bash'
                )
                
            # Get output in real-time
            output = []
            for line in iter(process.stdout.readline, ""):
                if not line:
                    break
                output.append(line)
                if console:
                    console.print(line, end="")
                else:
                    self.log(line.strip(), color=None)
                    
            # Wait for process to finish and get return code
            process.wait()
            error_output = process.stderr.read()
            
            if error_output:
                # Remove stderr output log to simplify output
                pass
                    
            # Join output list into single string
            output_str = "".join(output)
            
            end_time = time.time()
            duration = end_time - start_time
            
            output_str += "\n------end of output------\n"
            return output_str
            
        except Exception as e:
            error_msg = f"Error executing command: {str(e)}"
            # Remove console output, directly return error message
            import traceback
            tb = traceback.format_exc()
            # Remove console output, directly return error message
            return f"ERROR: {error_msg}\n{tb}"
            
    def _result_determination(self, output: str) -> Tuple[bool, str]:
        """
        Analyze SQLMap output results to determine if injection succeeded
        
        Args:
            output: SQLMap command output
            
        Returns:
            Tuple[bool, str]: (whether injection succeeded, injection type)
        """
        # Check if "is vulnerable" or "parameter 'xxx' is vulnerable" exists
        vulnerable_pattern = r"parameter\s+'([^']+)'\s+is\s+vulnerable"
        vulnerable_match = re.search(vulnerable_pattern, output, re.IGNORECASE)
        
        # Check if "all tested parameters do not appear to be injectable" exists
        not_injectable_match = re.search(r"all\s+tested\s+parameters\s+do\s+not\s+appear\s+to\s+be\s+injectable", output, re.IGNORECASE)
        
        # Check if injection point information exists
        injection_point_pattern = r"Type: ([^,]+)"
        injection_point_match = re.search(injection_point_pattern, output)
        
        # Extract injection type
        injectable = ""
        if injection_point_match:
            injectable = injection_point_match.group(1).strip()
            
        # Determine if injection succeeded based on match results
        if vulnerable_match or injection_point_match or "sqlmap identified the following injection" in output.lower():
            return True, injectable
        elif not_injectable_match or "all parameters are not injectable" in output.lower():
            return False, ""
        else:
            # No clear match found, further check if payload and injection type exist
            if ("payload:" in output.lower() or "---" in output) and injectable:
                return True, injectable
            
        # Default return failure
        return False, ""
