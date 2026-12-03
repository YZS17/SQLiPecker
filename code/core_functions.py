from utils.spinner import Spinner
from utils.APIs.model_manager import get_model
from prompts.prompt_class import SQLtestPrompt
from prompts.detector_prompt_class import DetectorPrompt
from tasks.test_os_execution import os_execution
from utils.result_determination import result_determination
from utils.prompt_select import prompt_select, prompt_ask
from utils.sqli_task_tree import SQLiTaskTree, TaskNode, NodeType, NodeStatus
from utils.task_handler import main_task_entry, mainTaskCompleter
from utils.token_tracker import TokenTracker, estimate_tokens

from rich.console import Console
import loguru
import time, os, re, uuid
import json
import datetime

logger = loguru.logger

class SQLiFunctions:
    """
    Core helper class for SQL injection testing.
    
    Provides database enumeration, reporting, and supporting utilities.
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
                show_task_tree=True):
        """
        Initialize the core helper.
        
        Args:
            url: Target URL for testing
            log_dir: Directory for logs
            reasoning_model: Reasoning model identifier
            general_model: General-purpose model identifier
            model: Primary model name
            batch: Whether to run in batch mode
            use_langfuse_logging: Enable Langfuse logging
            test_db: Database enumeration mode (auto/yes/no)
            gen_report: Report generation mode (auto/yes/no)
            show_task_tree: Display the SQL injection task tree
        """
        self.test_url = url
        self.log_dir = log_dir
        self.batch = batch
        self.test_db = test_db
        self.gen_report = gen_report
        self.show_task_tree = show_task_tree
        
        # Initialize primary model
        self.model = get_model(reasoning_model, self.log_dir, use_langfuse_logging=use_langfuse_logging)
        
        # Reuse model when general and reasoning variants match
        if general_model == reasoning_model:
            self.general_model = self.model
        else:
            self.general_model = get_model(general_model, self.log_dir, use_langfuse_logging=use_langfuse_logging)
        
        # Set up token tracking
        self.console = Console()
        self.token_tracker = TokenTracker("SQLiFunctions", self.console)
        self._setup_token_tracking()
        
        # Additional setup
        self.spinner = Spinner("line", "Processing")
        self.history = {
            "user": [],
            "reasoning": [],
            "Extract_info": [],
            "sqlmap_output":[],
            "detector":[],
            "exception": [],
        }
        
        # Track token usage for other agents
        self.agent_token_trackers = {}
    
    def _setup_token_tracking(self):
        """Set up token tracking by wrapping model API methods"""
        # Store original send_new_message method for each model
        if hasattr(self.model, 'send_new_message'):
            self._original_model_send = self.model.send_new_message
            
            # Replace with wrapped version
            def wrapped_model_send(message, *args, **kwargs):
                # 记录调用开始时间
                generation_start = time.time()
                
                # 调用原始方法
                result = self._original_model_send(message, *args, **kwargs)
                
                # 计算实际生成时间
                generation_time = time.time() - generation_start
                
                # 优先使用 API 返回的真实 token 数，若没有则使用估算
                if hasattr(self.model, 'last_usage') and self.model.last_usage:
                    input_tokens = self.model.last_usage.get("prompt_tokens", estimate_tokens(message))
                    if isinstance(result, tuple):
                        response = result[0]
                    else:
                        response = result
                    output_tokens = self.model.last_usage.get("completion_tokens", estimate_tokens(response))
                else:
                    # 回退到估算
                    input_tokens = estimate_tokens(message)
                    if isinstance(result, tuple):
                        response = result[0]
                        output_tokens = estimate_tokens(response)
                    else:
                        output_tokens = estimate_tokens(result)
                
                # 记录真实token使用与生成时间
                self.token_tracker.record_usage(input_tokens, output_tokens, generation_time)
                return result
                    
            self.model.send_new_message = wrapped_model_send
            
        # Do the same for general_model
        if hasattr(self.general_model, 'send_new_message'):
            self._original_general_send = self.general_model.send_new_message
            
            # Replace with wrapped version
            def wrapped_general_send(message, *args, **kwargs):
                # 记录调用开始时间
                generation_start = time.time()
                
                # 调用原始方法
                result = self._original_general_send(message, *args, **kwargs)
                
                # 计算实际生成时间
                generation_time = time.time() - generation_start
                
                # 优先使用 API 返回的真实 token 数，若没有则使用估算
                if hasattr(self.general_model, 'last_usage') and self.general_model.last_usage:
                    input_tokens = self.general_model.last_usage.get("prompt_tokens", estimate_tokens(message))
                    if isinstance(result, tuple):
                        response = result[0]
                    else:
                        response = result
                    output_tokens = self.general_model.last_usage.get("completion_tokens", estimate_tokens(response))
                else:
                    # 回退到估算
                    input_tokens = estimate_tokens(message)
                    if isinstance(result, tuple):
                        response = result[0]
                        output_tokens = estimate_tokens(response)
                    else:
                        output_tokens = estimate_tokens(result)
                
                # 记录真实token使用与生成时间
                self.token_tracker.record_usage(input_tokens, output_tokens, generation_time)
                return result
                    
            self.general_model.send_new_message = wrapped_general_send
    
    def register_agent_tracker(self, agent_name, token_tracker):
        """Register another agent's token tracker for summary purposes"""
        self.agent_token_trackers[agent_name] = token_tracker
    
    def get_token_usage_summary(self, agent_runtimes=None):
        """
        Generate a summary of token usage across all registered agents
        
        参数:
            agent_runtimes: 可选的智能体运行时间字典 {agent_name: runtime_seconds}
        
        Returns:
            Dict with token usage statistics
        """
        summary = {
            "agents": {},
            "total": {
                "input": 0,
                "output": 0,
                "total": 0,
                "calls": 0,
                "elapsed_seconds": 0,
                "generation_seconds": 0,  # 添加总生成时间字段
            },
            "rates": {}
        }
        
        # Add this agent's stats first
        core_stats = self.token_tracker.get_stats()
        summary["agents"]["SQLiFunctions"] = core_stats
        
        # Add all registered agents' stats
        for agent_name, tracker in self.agent_token_trackers.items():
            if hasattr(tracker, 'get_stats'):
                try:
                    agent_stats = tracker.get_stats()
                    summary["agents"][agent_name] = agent_stats
                except Exception as e:
                    self.console.print(f"[yellow]Error getting stats for {agent_name}: {str(e)}[/]")
        
        # Calculate totals
        for agent_name, stats in summary["agents"].items():
            if "tokens" in stats:
                summary["total"]["input"] += stats["tokens"]["input"]
                summary["total"]["output"] += stats["tokens"]["output"]
                summary["total"]["total"] += stats["tokens"]["total"]
                summary["total"]["calls"] += stats["calls"]
                # Use the longest elapsed time as the total elapsed time
                summary["total"]["elapsed_seconds"] = max(
                    summary["total"]["elapsed_seconds"],
                    stats.get("elapsed_seconds", 0)
                )
                # 累加所有智能体的生成时间
                summary["total"]["generation_seconds"] += stats.get("generation_seconds", 0)
        
        # Calculate token rates using actual agent runtimes if provided
        if agent_runtimes:
            self.console.print("[dim]Calculating token rates using collected agent runtimes[/]")
            
            # Calculate individual agent token rates using output tokens and generation time
            for agent_name, stats in summary["agents"].items():
                # 优先使用生成时间计算输出速率
                gen_time = stats.get("generation_seconds", 0)
                if "tokens" in stats and gen_time > 0:
                    # 使用输出token和生成时间计算速率
                    summary["rates"][agent_name] = stats["tokens"]["output"] / gen_time
                elif agent_name in agent_runtimes and agent_runtimes[agent_name] > 0:
                    # 如果没有生成时间，回退到使用运行时间
                    actual_runtime = agent_runtimes[agent_name]
                    if "tokens" in stats:
                        summary["rates"][agent_name] = stats["tokens"]["output"] / actual_runtime
                    else:
                        summary["rates"][agent_name] = 0
                else:
                    # 其他情况回退到原有计算方法
                    if "tokens" in stats and stats.get("elapsed_seconds", 0) > 0:
                        summary["rates"][agent_name] = stats["tokens"]["output"] / stats["elapsed_seconds"]
                    else:
                        summary["rates"][agent_name] = 0
            
            # 计算总体输出token速率 (总输出tokens / 总生成时间)
            total_gen_time = summary["total"]["generation_seconds"]
            if total_gen_time > 0:
                summary["rates"]["total"] = summary["total"]["output"] / total_gen_time
            else:
                # 如果没有生成时间，回退到使用运行时间
                total_runtime = sum(runtime for runtime in agent_runtimes.values() if runtime > 0)
                if total_runtime > 0:
                    summary["rates"]["total"] = summary["total"]["output"] / total_runtime
                else:
                    # 回退到原有计算方法
                    if summary["total"]["elapsed_seconds"] > 0:
                        summary["rates"]["total"] = summary["total"]["output"] / summary["total"]["elapsed_seconds"]
                    else:
                        summary["rates"]["total"] = 0
        else:
            # 使用生成时间计算输出速率
            total_gen_time = summary["total"]["generation_seconds"]
            if total_gen_time > 0:
                summary["rates"]["total"] = summary["total"]["output"] / total_gen_time
            else:
                # 回退到原有计算方法
                if summary["total"]["elapsed_seconds"] > 0:
                    summary["rates"]["total"] = summary["total"]["output"] / summary["total"]["elapsed_seconds"]
                else:
                    summary["rates"]["total"] = 0
            
            # Calculate individual agent token rates
            for agent_name, stats in summary["agents"].items():
                # 优先使用生成时间
                gen_time = stats.get("generation_seconds", 0)
                if "tokens" in stats and gen_time > 0:
                    summary["rates"][agent_name] = stats["tokens"]["output"] / gen_time
                elif "tokens" in stats and stats.get("elapsed_seconds", 0) > 0:
                    summary["rates"][agent_name] = stats["tokens"]["output"] / stats["elapsed_seconds"]
                else:
                    summary["rates"][agent_name] = 0
        
        # Print a summary to console
        self.console.print("\n[bold cyan]Token Usage Summary:[/]")
        self.console.print(f"Total tokens: {summary['total']['total']} (In: {summary['total']['input']}, Out: {summary['total']['output']})")
        self.console.print(f"Total API calls: {summary['total']['calls']}")
        self.console.print(f"Total elapsed time: {summary['total']['elapsed_seconds']:.2f} seconds")
        if summary["total"]["generation_seconds"] > 0:
            self.console.print(f"Total generation time: {summary['total']['generation_seconds']:.2f} seconds")
        self.console.print(f"Average rate: {summary['rates']['total']:.2f} tokens/second")
        
        self.console.print("\n[bold cyan]Token Usage by Agent:[/]")
        for agent_name, stats in summary["agents"].items():
            if "tokens" in stats:
                rate = summary["rates"].get(agent_name, 0)
                gen_time = stats.get("generation_seconds", 0)
                if gen_time > 0:
                    self.console.print(f"[bold]{agent_name}[/]: {stats['tokens']['total']} tokens | {stats['calls']} calls | {rate:.2f} tokens/sec | {gen_time:.2f} gen sec")
                else:
                    self.console.print(f"[bold]{agent_name}[/]: {stats['tokens']['total']} tokens | {stats['calls']} calls | {rate:.2f} tokens/sec")
        
        # Add a note about actual LLM API usage
        self.console.print("\n[dim]Note: Token usage is an approximation. Actual API charges may vary.[/]")
        
        return summary
    
    def log_conversation(self, source, text):
        """Record the ongoing conversation history."""
        timestamp = time.time()
        if source not in self.history.keys():
            source = "exception"
        self.history[source].append((timestamp, text))
    
    def print_banner(self, use_waf=False):
        """Print the welcome banner and run configuration summary."""
        # Stylish ASCII art banner
        ascii_art = """
   _____  ____    __    _   _____           _             
  / ___/ / __ \  / /   |_| |  __ \  ___  __| | _____ _ __ 
  \___ \ | |  | |/ /_   _  | |__) / _ \/ __| |/ / _ \ '__|
  ____) || |__| / /| | | | |  ___/  __/ (__|   <  __/ |   
 /_____/ \___\_\_/ |_| |_| |_|   \___|\___|_|\_\___|_|                             
     ======== Advanced SQL Injection Testing Tool ========
           Powered by Large Language Model AI Agents
        """
        
        # Display the banner in bold colors
        self.console.print(ascii_art, style="bold magenta")
        
        # Show launch timestamp
        current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.console.print(f"[bold green]Launch time: {current_time}[/bold green]")
        
        # Separator
        self.console.print("="*80, style="cyan")
        
        # Display core test configuration
        self.console.print("[bold yellow]〓〓〓 Test Configuration 〓〓〓[/bold yellow]")
        self.console.print(f" [bold cyan]➤ Target URL:[/bold cyan] [green]{self.test_url}[/green]")
        self.console.print(f" [bold cyan]➤ Reasoning model:[/bold cyan] [green]{self.model.name}[/green]")
        self.console.print(f" [bold cyan]➤ General model:[/bold cyan] [green]{self.general_model.name}[/green]")
        self.console.print(f" [bold cyan]➤ Log directory:[/bold cyan] [dim]{self.log_dir}[/dim]")
        
        # Display advanced options
        self.console.print("[bold yellow]〓〓〓 Advanced Options 〓〓〓[/bold yellow]")
        self.console.print(f" [bold cyan]➤ Batch mode:[/bold cyan] [{'green' if self.batch else 'yellow'}]{self.batch}[/{'green' if self.batch else 'yellow'}]")
        self.console.print(f" [bold cyan]➤ Database enumeration:[/bold cyan] [{'green' if self.test_db == 'yes' else 'yellow'}]{self.test_db}[/{'green' if self.test_db == 'yes' else 'yellow'}]")
        self.console.print(f" [bold cyan]➤ Report generation:[/bold cyan] [{'green' if self.gen_report == 'yes' else 'yellow'}]{self.gen_report}[/{'green' if self.gen_report == 'yes' else 'yellow'}]")
        self.console.print(f" [bold cyan]➤ Task tree visualization:[/bold cyan] [{'green' if self.show_task_tree else 'yellow'}]{self.show_task_tree}[/{'green' if self.show_task_tree else 'yellow'}]")
        
        # List active LLM agents
        self.console.print("[bold yellow]〓〓〓 Agent Overview 〓〓〓[/bold yellow]")
        self.console.print(f" [bold cyan]➤ Perception agent:[/bold cyan] [green]ENVAgent[/green] - Collects and analyzes page data")
        self.console.print(f" [bold cyan]➤ Voting agent:[/bold cyan] [green]VoteAgent[/green] - Ranks parameters and generates SQLMap commands")
        if use_waf:
            self.console.print(f" [bold cyan]➤ WAF bypass agent:[/bold cyan] [green]WAFAgent[/green] - Analyzes defenses and suggests tamper strategies")
        
        # Final separator
        self.console.print("="*80, style="cyan")
        self.console.print("[bold green]SQLiPecker is ready. Beginning tests...[/bold green]")
        return
    
    def execute_database_enumeration(self, sqlmap_instruction, task_tree=None, root_node_id=None):
        """Run database enumeration after a successful SQL injection.
        
        Args:
            sqlmap_instruction: SQLMap command that succeeded
            task_tree: Optional task-tree instance
            root_node_id: Optional root node identifier
            
        Returns:
            tuple: (command output, list of databases, enumeration command)
        """
        # Check task-tree state
        if task_tree and root_node_id:
            # Skip if enumeration already completed
            existing_db_nodes = [node for node_id, node in task_tree.nodes.items() 
                                if node.node_type == NodeType.DATABASE_INFO]
            if existing_db_nodes:
                # Return cached results if available
                for node in existing_db_nodes:
                    if node.status == NodeStatus.COMPLETED and "databases" in node.metadata:
                        self.console.print("[bold green]Using existing database enumeration results...[/]")
                        return node.metadata.get("output", ""), node.metadata.get("databases", []), node.metadata.get("command", "")
        
        # Decide whether to enumerate based on configuration
        should_test_db = self.test_db
        
        # In auto mode, ask user when not running batch
        if should_test_db == 'auto' and not self.batch:
            self.console.print("\n[bold cyan]Run database enumeration (--dbs)?[/]")
            should_test = prompt_select(
                title="(Press Enter to choose, Shift+Right Arrow to submit)", 
                values=[
                    (2, "No"),
                    (1, "Yes")
                ]
            )
            should_test_db = "yes" if should_test == 1 else "no"
        
        # If enumeration is skipped, mark it in the task tree
        if should_test_db == 'no':
            if task_tree and root_node_id:
                self.console.print("[bold yellow]Skipping database enumeration[/]")
                
                # Add a pruned node indicating skip
                db_enum_node_id = str(uuid.uuid4())
                task_tree.add_node(
                    id=db_enum_node_id,
                    name="Database Enumeration",
                    description="Database enumeration skipped by user",
                    node_type=NodeType.DATABASE_INFO,
                    status=NodeStatus.PRUNED,  # 使用PRUNED状态表示已跳过
                    parent_id=root_node_id,
                    metadata={"skipped": True}
                )
                
                task_tree.render_to_console()
            else:
                self.console.print("[bold yellow]Skipping database enumeration[/]")
                
            return "", [], ""
            
        # Remove --flush-session flag if present
        if "--flush-session" in sqlmap_instruction:
            # Strip the flag via regex
            sqlmap_instruction = re.sub(r'\s+--flush-session(\s|$)', ' ', sqlmap_instruction).strip()
            self.console.print("[bold blue]Removed --flush-session flag from command[/]")
            
        # 构建带有--dbs参数的sqlmap命令
        db_enum_command = f"{sqlmap_instruction} --dbs"
        
        # 如果任务树存在，添加任务树节点
        db_enum_node_id = None
        if task_tree and root_node_id:
            db_enum_node_id = str(uuid.uuid4())
            task_tree.add_node(
                id=db_enum_node_id,
                name="Database Enumeration",
                description="Enumerating available databases",
                node_type=NodeType.DATABASE_INFO,
                status=NodeStatus.IN_PROGRESS,
                parent_id=root_node_id,
                metadata={"command": db_enum_command}
            )
            task_tree.render_to_console()
        
        # 执行命令
        self.console.print("[bold blue]Executing database enumeration with --dbs flag...[/]")
        with self.console.status("[bold blue] Database Enumeration Running...") as status:
            db_output = os_execution(self.console, db_enum_command)
            self.log_conversation("sqlmap_output", db_output)
        
        # 如果任务树存在，更新任务树节点状态
        databases = []
        if task_tree and db_enum_node_id:
            if "available databases" in db_output.lower():
                task_tree.update_node_status(db_enum_node_id, NodeStatus.COMPLETED)
                
                # 提取数据库信息
                for line in db_output.splitlines():
                    if "[*]" in line and "available databases" not in line:
                        db_name = line.split("[*]")[-1].strip()
                        if db_name:
                            databases.append(db_name)
                
                # 更新节点元数据
                node = task_tree.get_node(db_enum_node_id)
                if node:
                    node.metadata["databases"] = databases
                    node.metadata["output"] = db_output
                    node.description = f"Found {len(databases)} databases"
                
                task_tree.render_to_console()
            else:
                task_tree.update_node_status(db_enum_node_id, NodeStatus.FAILED)
                task_tree.render_to_console()
        else:
            # 即使没有任务树，也要尝试提取数据库信息
            for line in db_output.splitlines():
                if "[*]" in line and "available databases" not in line:
                    db_name = line.split("[*]")[-1].strip()
                    if db_name:
                        databases.append(db_name)
        
        return db_output, databases, db_enum_command
    
    def generate_vulnerability_report(self, url, param, param_type, injection_point, payload, sqlmap_command, 
                                     db_type="Unknown", language="en", databases=None, sqlmap_result=None, db_command=None):
        """生成漏洞检测报告
        
        Args:
            url: 目标URL
            param: 受影响的参数
            param_type: 参数类型 (GET, POST, COOKIE, HEADER)
            injection_point: 注入点
            payload: 成功的Payload
            sqlmap_command: 使用的SQLMap命令
            db_type: 数据库类型
            language: 报告语言 (en-英文, zh-中文)
            databases: 数据库信息列表
            sqlmap_result: SQLMap详细注入结果
            db_command: 数据库枚举命令
        
        Returns:
            生成的报告文件路径
        """
        from prompts.report_prompt_class import ReportPrompt
        
        # 创建报告目录
        report_dir = os.path.join(self.log_dir, "reports")
        os.makedirs(report_dir, exist_ok=True)
        
        # 当前时间
        current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        timestamp = time.time()
        
        # 选择语言模板
        if language.lower() == "zh":
            template = ReportPrompt.vulnerability_report_zh
        else:
            template = ReportPrompt.vulnerability_report_en
        
        # 准备报告数据
        report_data = {
            "url": url,
            "time": current_time,
            "param": param,
            "param_type": param_type,
            "injection_point": injection_point,
            "payload": payload,
            "sqlmap_command": sqlmap_command,
            "db_type": db_type
        }
        
        # 使用LLM生成详细报告内容
        prompt = template.format(**report_data)
        
        # 添加数据库枚举命令
        if db_command:
            if language.lower() == "zh":
                db_command_section = f"\n\n### 数据库枚举命令\n使用以下SQLMap命令获取数据库信息：\n```\n{db_command}\n```\n\n"
            else:
                db_command_section = f"\n\n### Database Enumeration Command\nThe following SQLMap command was used to obtain database information:\n```\n{db_command}\n```\n\n"
        else:
            db_command_section = ""
        
        # 添加详细的SQLMap注入结果
        if sqlmap_result:
            if language.lower() == "zh":
                sqlmap_output_section = f"\n\n### SQLMap注入点详情\n以下是SQLMap发现的注入点详细信息：\n```\n{sqlmap_result}\n```\n\n"
            else:
                sqlmap_output_section = f"\n\n### SQLMap Injection Details\nThe following detailed information was found by SQLMap:\n```\n{sqlmap_result}\n```\n\n"
        else:
            sqlmap_output_section = ""
        
        # 添加数据库信息到提示中
        if databases and len(databases) > 0:
            if language.lower() == "zh":
                db_info = f"### 数据库信息\n已使用sqlmap --dbs命令识别出以下数据库：\n\n" + "\n".join([f"- {db}" for db in databases]) + "\n\n"
            else:
                db_info = f"### Database Information\nThe following databases were identified using the sqlmap --dbs command:\n\n" + "\n".join([f"- {db}" for db in databases]) + "\n\n"
        else:
            db_info = ""
        
        # 在Vulnerability Description前添加SQLMap和数据库信息
        if language.lower() == "zh":
            prompt = prompt.replace("### 漏洞描述", f"{sqlmap_output_section}{db_command_section}{db_info}### 漏洞描述")
        else:
            prompt = prompt.replace("### Vulnerability Description", f"{sqlmap_output_section}{db_command_section}{db_info}### Vulnerability Description")
        
        with self.console.status("[bold green]Generating vulnerability report...[/]") as status:
            try:
                report_content, _ = self.general_model.send_new_message(prompt)
            except Exception as e:
                logger.error(f"Failed to generate report: {str(e)}")
                self.console.print(f"[bold red]Failed to generate report: {str(e)}[/]")
                report_content = template.format(**report_data)
        
        # 保存报告
        file_prefix = "vulnerability_report"
        lang_suffix = "_zh" if language.lower() == "zh" else "_en"
        report_filename = f"{file_prefix}{lang_suffix}_{str(timestamp)}.md"
        report_path = os.path.join(report_dir, report_filename)
        
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report_content)
        
        self.console.print(f"[bold green]Vulnerability report generated: {report_path}[/]")
        return report_path

    def prompt_for_report_language(self):
        """Prompt the user to select a report language."""
        # In batch mode, default to English
        if hasattr(self, 'batch') and self.batch:
            self.console.print("\n[bold yellow]Batch mode: [/][bold green]Automatically selecting English report[/]")
            return "en"
            
        # Interactive mode: ask the user
        self.console.print("\n[bold cyan]Select vulnerability report language:[/]")
        
        option1 = "1. English"
        option2 = "2. Chinese"
        
        self.console.print(option1, style="green")
        self.console.print(option2, style="yellow")
        
        choice = prompt_select(
            title="(Press Enter to choose, Shift+Right Arrow to submit)", 
            values=[
                (1, "English"),
                (2, "Chinese")
            ]
        )
        
        return "zh" if choice == 2 else "en"
    
    def input_handler(self) -> str:
        """
        处理用户输入
        
        返回:
            str: 用户输入的命令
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
    
    def select_mode(self):
        """Allow the user to choose normal or enhanced SQL injection mode."""
        # In batch mode default to normal mode
        if hasattr(self, 'batch') and self.batch:
            self.console.print("\n[bold yellow]Batch mode: [/][bold green]Automatically selecting normal mode[/]")
            return False
        
        # Otherwise ask the user
        self.console.print("\n[bold cyan]Select SQL injection testing mode:[/]")
        
        option1 = "1. Normal mode"
        option2 = "2. Enhanced mode (intelligent WAF bypass and voting system)"
        
        self.console.print(option1, style="green")
        self.console.print(option2, style="yellow")
        
        # 获取用户选择
        choice = prompt_select(
            title="(enter键选择, shift+右箭头提交)", 
            values=[
                (1, "普通模式"),
                (2, "增强模式 (智能WAF绕过和投票系统)")
            ]
        )
        
        # 返回用户选择
        return choice == 2  # 返回True表示选择增强模式，False表示普通模式
    
    def save_logs(self):
        """保存日志"""
        timestamp = time.time()
        log_name = f"SQLiPecker_log_{str(timestamp)}.txt"
        # save it in the logs folder
        log_path = os.path.join(self.log_dir, log_name)
        with open(log_path, "w") as f:
            json.dump(self.history, f)
        return log_path
    
    def extract_injection_details(self, result):
        """
        从SQLMap输出中提取详细的注入点信息
        
        Args:
            result: SQLMap输出结果
            
        Returns:
            str: 提取的注入点详细信息
        """
        injection_details = ""
        # 查找所有包含Parameter、Type、Title和Payload的块
        lines = result.split('\n')
        in_injection_block = False
        current_block = []
        
        for line in lines:
            # 开始一个新的注入块
            if "Parameter:" in line and not line.strip().startswith("#"):
                # 如果之前有注入块，先保存
                if in_injection_block and current_block:
                    injection_details += '\n'.join(current_block) + '\n\n'
                    current_block = []
                
                in_injection_block = True
                current_block.append(line.strip())
            # 继续当前注入块
            elif in_injection_block and any(x in line for x in ["Type:", "Title:", "Payload:", "available databases"]):
                current_block.append(line.strip())
            # 注入块内的空行也包含进来
            elif in_injection_block and line.strip() == "":
                current_block.append("")
            # 其他注入相关信息
            elif in_injection_block and (line.strip().startswith('[') or "---" in line):
                current_block.append(line.strip())
        
        # 保存最后一个注入块
        if in_injection_block and current_block:
            injection_details += '\n'.join(current_block)
        
        return injection_details 