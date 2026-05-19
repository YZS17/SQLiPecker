from utils.spinner import Spinner
from utils.APIs.model_manager import get_model
from prompts.detector_prompt_class import DetectorPrompt
from utils.sqli_task_tree import SQLiTaskTree, TaskNode, NodeType, NodeStatus
from tasks.crawler import crawl_html, get_loggin_html
from utils.trans_jpg2txt import trans_jpg2txt
from utils.task_handler import main_task_entry, mainTaskCompleter
from utils.token_tracker import TokenTracker, estimate_tokens

from rich.console import Console
from bs4 import BeautifulSoup
import requests
import loguru
import time, os, uuid
import json
import datetime
import re

logger = loguru.logger

class ENVAgent:
    """
    Environment perception and SQLiTT task-tree agent.

    Responsibilities:
    - Gather and analyze page information
    - Extract candidate parameters
    - Build and manage the SQL injection task tree
    """
    def __init__(self, 
                url="",
                log_dir="logs",
                reasoning_model='',
                general_model='',
                model='',
                batch=False,
                use_langfuse_logging=False,
                muti_pages=False,
                test_db='auto',
                gen_report='auto',
                show_task_tree=True,
                cookie=None):
        """
        Initialize the environment-awareness agent.
        
        Args:
            url: Target URL for testing
            log_dir: Directory for log files
            reasoning_model: Name of the reasoning model
            general_model: Name of the general-purpose model
            model: Model identifier
            batch: Whether batch mode is enabled
            use_langfuse_logging: Enable Langfuse logging
            muti_pages: Enable multi-page crawling mode
            test_db: Control database enumeration (auto/yes/no)
            gen_report: Control report generation (auto/yes/no)
            show_task_tree: Display the SQL injection task tree
            cookie: Cookie string for authenticated requests
        """
        # Initialize timing fields without starting the clock
        self.start_time = None
        self.console = Console()
        self.total_runtime = 0  # Cumulative runtime across multiple executions
        
        # Persist whether the task tree should be rendered
        self.show_task_tree = show_task_tree
        self.log_dir = log_dir
        self.test_url = url
        self.batch = batch
        self.muti_page = muti_pages
        self.page_info = ''
        # Configuration for database enumeration and report generation
        self.test_db = test_db
        self.gen_report = gen_report
        self.cookie = cookie  # Persist cookie for downstream requests

        logger.add(sink=os.path.join(log_dir, "testSQL.log"))
        self.reasoning_model_name = reasoning_model
        self.general_model_name = general_model
        self.model_name = model
        self.model = get_model(reasoning_model, self.log_dir, use_langfuse_logging=use_langfuse_logging)
        
        # Reuse the reasoning model instance when the names match
        if general_model == reasoning_model:
            self.general_model = self.model
        else:
            self.general_model = get_model(general_model, self.log_dir, use_langfuse_logging=use_langfuse_logging)
        
        # Initialize token trackers
        self.token_tracker = TokenTracker("ENVAgent", self.console)
        self._setup_token_tracking()
        
        self.extract_session_id = None
        self.reasoning_session_id = None
        self.general_session_id = None
        self.Method = None
        self.param = []
        self.prompts_detector = DetectorPrompt
        self.param_test_dict = {}

        self.spinner = Spinner("line", "Processing")
        self.history = {
            "user": [],
            "reasoning": [],
            "Extract_info": [],
            "sqlmap_output":[],
            "detector":[],
            "exception": [],
        }
        
        # Initialize the SQLi Task Tree
        if self.show_task_tree:
            self.task_tree = SQLiTaskTree(
                name="SQL Injection Analysis",
                description=f"Target URL: {self.test_url}"
            )
            
            # Add root information collection node
            self.root_node_id = str(uuid.uuid4())
            self.task_tree.add_node(
                id=self.root_node_id,
                name="Information Collection",
                description="Initial information gathering about the target",
                node_type=NodeType.INFO_COLLECTION,
                status=NodeStatus.PENDING
            )
        else:
            # Use None to avoid attribute errors elsewhere
            self.task_tree = None
            self.root_node_id = None
            
        # Task completion bookkeeping
        self.is_completed = False
        self.end_time = None

    def start_timing(self):
        """Start ENVAgent timing explicitly so callers can trigger it on demand."""
        if not self.start_time:  # Prevent double starts
            self.start_time = time.time()
            self.console.print(f"[bold cyan]🔍 ENVAgent started at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/]")
        return self.start_time
        
    def reset_timing(self):
        """Reset the timer to support multiple invocations."""
        # If there is an unfinished session, fold it into the cumulative runtime
        if self.start_time and not self.is_completed:
            current_time = time.time()
            elapsed = current_time - self.start_time
            self.total_runtime += elapsed
            self.console.print(f"[bold yellow]⚠️ ENVAgent timer reset, cumulative runtime: {self.total_runtime:.2f}s[/]")
        
        # Clear timing state
        self.start_time = None
        self.end_time = None
        self.is_completed = False
        return self.total_runtime
    
    def mark_as_completed(self):
        """Mark the perception agent as completed and record finish time."""
        if not self.is_completed:
            # Ensure timing was started
            if not self.start_time:
                self.start_timing()
                
            # Record completion timestamp
            self.end_time = time.time()
            self.is_completed = True
            
            # Accumulate this session's runtime
            runtime = self.end_time - self.start_time
            self.total_runtime += runtime
            
            self.console.print(f"[bold green]✅ ENVAgent finished at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/]")
            self.console.print(f"[bold green]ENVAgent runtime this session: {runtime:.2f}s[/]")
            self.console.print(f"[bold green]ENVAgent cumulative runtime: {self.total_runtime:.2f}s[/]")
            return runtime
        return self.end_time - self.start_time if self.end_time and self.start_time else 0
    
    def get_runtime(self):
        """Return total runtime, including SQLMap execution time."""
        if not self.start_time:
            return self.total_runtime  # If never started, return accumulated time
            
        if self.is_completed and self.end_time:
            return self.total_runtime  # Already completed; return cumulative runtime
            
        # Otherwise add current session to cumulative runtime
        current_time = time.time()
        current_session_time = current_time - self.start_time
        return self.total_runtime + current_session_time

    def _setup_token_tracking(self):
        """Set up token tracking by wrapping model API methods"""
        # Store original send_new_message method for each model
        if hasattr(self.model, 'send_new_message'):
            self._original_model_send = self.model.send_new_message
            
            # Replace with wrapped version
            def wrapped_model_send(message, *args, **kwargs):
                # Track invocation start time
                generation_start = time.time()
                
                # Delegate to the original implementation
                result = self._original_model_send(message, *args, **kwargs)
                
                # Measure elapsed generation time
                generation_time = time.time() - generation_start
                
                # Prefer API-reported token counts; fall back to estimates
                if hasattr(self.model, 'last_usage') and self.model.last_usage:
                    input_tokens = self.model.last_usage.get("prompt_tokens", estimate_tokens(message))
                    if isinstance(result, tuple):
                        response = result[0]
                    else:
                        response = result
                    output_tokens = self.model.last_usage.get("completion_tokens", estimate_tokens(response))
                else:
                    # Estimate token usage when metrics are unavailable
                    input_tokens = estimate_tokens(message)
                    if isinstance(result, tuple):
                        response = result[0]
                        output_tokens = estimate_tokens(response)
                    else:
                        output_tokens = estimate_tokens(result)
                
                # Record token usage and generation time
                self.token_tracker.record_usage(input_tokens, output_tokens, generation_time)
                return result
                    
            self.model.send_new_message = wrapped_model_send
            
        # Do the same for general_model
        if hasattr(self.general_model, 'send_new_message'):
            self._original_general_send = self.general_model.send_new_message
            
            # Replace with wrapped version
            def wrapped_general_send(message, *args, **kwargs):
                # Track invocation start time
                generation_start = time.time()
                
                # Delegate to the original implementation
                result = self._original_general_send(message, *args, **kwargs)
                
                # Measure elapsed generation time
                generation_time = time.time() - generation_start
                
                # Prefer API-reported token counts; fall back to estimates
                if hasattr(self.general_model, 'last_usage') and self.general_model.last_usage:
                    input_tokens = self.general_model.last_usage.get("prompt_tokens", estimate_tokens(message))
                    if isinstance(result, tuple):
                        response = result[0]
                    else:
                        response = result
                    output_tokens = self.general_model.last_usage.get("completion_tokens", estimate_tokens(response))
                else:
                    # Estimate token usage when metrics are unavailable
                    input_tokens = estimate_tokens(message)
                    if isinstance(result, tuple):
                        response = result[0]
                        output_tokens = estimate_tokens(response)
                    else:
                        output_tokens = estimate_tokens(result)
                
                # Record token usage and generation time
                self.token_tracker.record_usage(input_tokens, output_tokens, generation_time)
                return result
                    
            self.general_model.send_new_message = wrapped_general_send

    def log_conversation(self, source, text):
        """
        append the conversation into the history

        Parameters:
        ----------
        source: str
            the source of the conversation
        text: str
            the content of the conversation
        """
        # append the conversation into the history
        timestamp = time.time()
        if source not in self.history.keys():
            # an exception
            source = "exception"
        self.history[source].append((timestamp, text))

    # Information gathering and discovery of navigable pages
    def Info_env(self, prompts):
        """
        Retrieve page content and metadata for linked subpages.
        
        Args:
            prompts: Prompt template helper
            
        Returns:
            str: Consolidated page summary
        """
        loggin_html_content = ''
        name_passwd = ''
        response_header = ''
        request_header_post = ''
        # Fetch page content and discover subpages
        html_content, href, request_header_get = crawl_html(self.test_url, cookie=self.cookie)
        Extracted_content = self.Info_extract(html_content)
        self.Method="GET"
        # Determine whether the page uses POST submissions and capture login data
        POST = True if 'type="submit"' in html_content else False
        if POST:
            self.Method="POST"
            loggin_html_content,request_header_post,response_header,name_passwd = get_loggin_html(self.console, self.test_url, cookie=self.cookie)
            if loggin_html_content is not None:
                loggin_html_content = self.Info_extract(loggin_html_content)
            else:
                loggin_html_content = ""

        if href:
            for i in range(len(href)):
                # Retrieve content for each subpage (nested links currently ignored)
                sub_html_content, sub_href, sub_request_header = crawl_html(self.test_url+href[i]["link"], cookie=self.cookie)
                href[i]['extract_info'] = self.Info_extract(sub_html_content)
                
        # Prepare structured data for downstream usage
        self.page_info = prompts.background_info_generate(self.muti_page, Extracted_content, self.test_url, href, name_passwd, loggin_html_content, request_header_get, request_header_post)
        primary_info = self.page_info + prompts.First_Instruction + prompts.Instruction_Only
        # # Optionally sanitize primary_info with clean_html_content
        # # Optionally sanitize page_info with clean_html_content
        # self.page_info = self.clean_html_content(self.page_info)
        # primary_info = self.clean_html_content(primary_info)
        self.console.print("[Primary Info]:\n"+self.page_info)
        return primary_info

    # Extract useful information from raw HTML
    def Info_extract(self, html_info):
        """
        Extract useful information from HTML markup.
        
        Args:
            html_info: Original HTML content
            
        Returns:
            str: Processed textual content
        """
        if html_info is None:
            return ""
        text = html_info.replace("\r", " ").replace("\n", " ")
        return text + trans_jpg2txt(html_info)

    def clean_html_content(self, html_content):
        """
        Sanitize HTML by stripping noise while retaining key information.
        
        Args:
            html_content: Original HTML text
            
        Returns:
            str: Sanitized HTML content
        """
        # Parse HTML content with BeautifulSoup
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Extract plain text content
            text_content = ""
            
            # Aggregate stripped strings
            for text in soup.stripped_strings:
                text_content += text + " "
            
            # Capture form metadata
            forms = ""
            for form in soup.find_all('form'):
                action = form.get('action', '')
                method = form.get('method', 'GET').upper()
                
                # Record the form submission target
                if action:
                    forms += f"<form action=\"{action}\" method=\"{method}\">"
                else:
                    forms += f"<form method=\"{method}\">"
                
                for inp in form.find_all('input'):
                    forms += f"<input name=\"{inp.get('name', '')}\" type=\"{inp.get('type', '')}\" value=\"{inp.get('value', '')}\"/> "
                
                forms += "</form> "
            
            # # Optionally capture image metadata
            # images = ""
            # for img in soup.find_all('img'):
            #     images += f"<img src=\"{img.get('src', '')}\"/> "
            
            # Record parameterized links (potential injection points)
            links_with_params = ""
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                # Only keep URLs containing parameters
                if '?' in href and '=' in href:
                    links_with_params += f"<a href=\"{href}\">{link.text.strip()}</a> "
            
            # Track image sources that include parameters (potential upload targets)
            for img in soup.find_all('img', src=True):
                src = img.get('src', '')
                if '.php' in src:
                    links_with_params += f"<img src=\"{src}\"/> "
            
            # Identify SQL error messages when present
            sql_error = ""
            error_text = re.search(r'Issue with your mysql:.*?(?=<)', html_content)
            if error_text:
                sql_error = error_text.group(0)
            
            # Combine extracted artifacts
            cleaned_content = text_content + forms
            if links_with_params:
                cleaned_content += " [Testable URLs]: " + links_with_params
            # Append SQL error information
            if sql_error:
                cleaned_content += " " + sql_error
                
            return cleaned_content.strip()
        except Exception as e:
            # Fallback to the original HTML on parse failure
            return html_content

    def get_tested_page_info(self, param, prompts_detector):
        """
        Retrieve information about test pages for a given parameter.
        
        Args:
            param: Parameter descriptor string
            prompts_detector: Detector prompt helper
            
        Returns:
            str: Formatted test page summary
        """
        test_info = ""
        if "GET" in param:
            self.Method = "GET"
            # Compose the payload URL, respecting existing query strings
            base_url = self.test_url.split('?')[0] if '?' in self.test_url else self.test_url
            test_payload = base_url + "?" + param[:param.find("(")].strip() + "='"
            # Carry over user-provided cookies during testing
            html_content, href, request_header = crawl_html(test_payload, cookie=self.cookie)
            # print(html_content)
            # Sanitize HTML before summarizing
            cleaned_content = self.clean_html_content(html_content)
            # print(cleaned_content)
            test_info += "\n"+prompts_detector.test_page(payload=test_payload, result=cleaned_content)
            return test_info
        elif "POST" in param:
            self.Method = "POST"
            param_name = param[:param.find("(")].strip()
            test_payload = param_name + "='"
            # get_loggin_html expects payload data as a dictionary
            test_data = {param_name: "'"}
            html_content,request_header,response_header,name_passwd = get_loggin_html(self.console, self.test_url, test_data, cookie=self.cookie)
            # Sanitize HTML before summarizing
            cleaned_content = self.clean_html_content(html_content) if html_content else "None"
            test_info += "\n"+prompts_detector.test_page(payload=test_payload, result=cleaned_content)
            return test_info
        elif "COOKIE" in param:
            param_name = param[:param.find("(")].strip()
            # Preserve existing cookies and override the test parameter
            test_cookie = self.cookie if self.cookie else ""
            if test_cookie and param_name not in test_cookie:
                # Append the test parameter to the existing cookie
                test_cookie = f"{test_cookie}; {param_name}=111'"
            else:
                # Replace or create the test parameter
                test_cookie = f"{param_name}=111'"
            headers = {"Cookie": test_cookie}
            response = requests.get(self.test_url, headers=headers)
            html_content = response.text
            # Sanitize HTML before summarizing
            cleaned_content = self.clean_html_content(html_content)
            test_info += "\n"+prompts_detector.test_page(payload=str(headers), result=cleaned_content)
            return test_info
        else:
            if "Referer" in param or "REFERER" in param:
                header_1 = {"Referer": "http://example.com'"}  # Example Referer with quote
            elif "User-Agent" in param or "USER-AGENT" in param:
                header_1 = {"User-Agent": "Mozilla/5.0'"}  # Example User-Agent with quote
            else:
                header_1 = {param[:param.find("(")].strip():"'"}
            
            # Attach user-supplied cookie headers when provided
            if self.cookie:
                header_1['Cookie'] = self.cookie
            
            if self.Method == "GET":
                page = requests.get(url=self.test_url, headers=header_1)
                # Use the full response body for analysis
                html_content = page.text
                # Sanitize HTML before summarizing
                cleaned_content = self.clean_html_content(html_content)
                test_info += "\n"+prompts_detector.test_page(payload=str(header_1), result=cleaned_content)
            elif self.Method == "POST":
                # Check if self.param is empty before accessing it
                if not self.param:
                    # Default to a single admin payload when parameters are unknown
                    data = {param[:param.find("(")].strip(): "admin"}
                else:
                    # Preserve existing parameter ordering
                    data = {self.param[0]: "admin"}
                    for param_name in self.param[1:]:
                        data[param_name] = "admin"
                page = requests.post(url=self.test_url, data=data, headers=header_1)
                # Use the full response body for analysis
                html_content = page.text
                # Sanitize HTML before summarizing
                cleaned_content = self.clean_html_content(html_content)
                test_info += "\n"+prompts_detector.test_page(payload=str(header_1), result=cleaned_content)
            return test_info

    def extract_parameters(self, prompts):
        """
        Extract parameters that may be injectable.
        
        Args:
            prompts: Prompt template helper
            
        Returns:
            tuple: (parameter list, parameter test information)
        """
        from tasks.extract_sqlmap_instruction import get_list
        
        with self.console.status("[bold blue] SQLiPecker extract parameters might be injectable...") as status:
            (
                response,
                self.general_session_id,
            ) = self.general_model.send_new_message(
                prompts.generate_params_list.format(Background=self.page_info),
            )
            
        params_list = get_list(response)
        paramlist = ""
        self.console.print("[Params List]:\n"+str(params_list), style="yellow")
        if "POST" in str(params_list):
            for param in params_list:
                paramlist += (param+"\n")
                if "POST" in param:
                    self.param.append(param[:param.find("(")].strip())
        elif "GET" in str(params_list):
            for param in params_list:
                paramlist += (param+"\n")
                if "GET" in param:
                    self.param.append(param[:param.find("(")].strip())
                    
        test_info = ""
        with self.console.status("[bold blue] Getting test page info...") as status:
            for param in params_list:
                info = self.get_tested_page_info(param, self.prompts_detector)
                test_info += info
                self.param_test_dict[param] = info
                
        self.console.print("[test_info] "+ test_info)
        
        # Update the task tree with detected parameters when enabled
        if self.show_task_tree and self.task_tree:
            info_node_id = self.root_node_id
            self.task_tree.update_node_status(info_node_id, NodeStatus.COMPLETED)
            
            # Add each parameter as a potential injection point
            for i, param in enumerate(params_list):
                param_id = str(uuid.uuid4())
                param_name = param[:param.find("(")] if "(" in param else param
                param_type = param[param.find("(")+1:param.find(")")] if "(" in param and ")" in param else "Unknown"
                
                self.task_tree.add_node(
                    id=param_id,
                    name=f"Injection Point: {param_name}",
                    description=f"Type: {param_type}, Priority: {i+1}",
                    node_type=NodeType.INJECTION_POINT,
                    status=NodeStatus.PENDING,
                    priority=len(params_list)-i,  # Higher priority for first items
                    parent_id=info_node_id,
                    metadata={"parameter": param_name, "type": param_type}
                )
            
            # Render the updated task tree
            self.task_tree.render_to_console()
            
        return params_list, test_info, paramlist

    def input_handler(self) -> str:
        """
        Handle user input commands.
        
        Returns:
            str: Command keyword entered by the user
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