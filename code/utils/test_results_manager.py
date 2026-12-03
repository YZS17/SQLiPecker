import os
import json
import time
import shutil
import glob
import re
from datetime import datetime

class TestResultsManager:
    """
    Manages test results storage with a standardized directory structure
    
    Structure:
    - results_root/
      - index.json (contains all test metadata)
      - 000001/ (sequential test ID)
        - meta.json (test metadata)
        - terminal/ (terminal output logs)
        - tokens/ (token usage summaries)
        - injection/ (injection results by parameter)
    """
    def __init__(self, results_root="test_results"):
        self.results_root = results_root
        self.index_path = os.path.join(results_root, "index.json")
        
        # Create directory if it doesn't exist
        if not os.path.exists(results_root):
            os.makedirs(results_root)
        
        # Initialize index file if it doesn't exist
        if not os.path.exists(self.index_path):
            with open(self.index_path, "w", encoding="utf-8") as f:
                json.dump({"tests": []}, f, ensure_ascii=False, indent=2)
        
        # Load existing index
        with open(self.index_path, "r", encoding="utf-8") as f:
            self.index = json.load(f)
    
    def _generate_next_id(self):
        """Generate the next sequential ID for test results"""
        tests = self.index.get("tests", [])
        if not tests:
            return "000001"
        
        # Get the highest existing ID
        ids = [test.get("id", "000000") for test in tests]
        try:
            max_id = max([int(id) for id in ids if id.isdigit()])
            return f"{max_id + 1:06d}"
        except:
            # Fallback if there's an error
            return f"{len(tests) + 1:06d}"
    
    def create_test(self, url, test_type="sqli_test", options=None):
        """
        Create a new test entry and return its ID
        
        Args:
            url (str): Target URL
            test_type (str): Type of test (sqli_test, sqlmap_direct)
            options (dict): Test options
            
        Returns:
            str: The test ID
        """
        # Generate a new sequential ID
        test_id = self._generate_next_id()
        
        # Generate legacy test ID for backward compatibility
        legacy_test_id = f"test_{int(time.time())}"
        
        # Create timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Create metadata
        meta = {
            "id": test_id,
            "legacy_id": legacy_test_id,
            "url": url,
            "type": test_type,
            "options": options or {},
            "timestamp": timestamp,
            "created_at": int(time.time()),
            "status": "initializing",
            "target": self._extract_target_from_url(url)
        }
        
        # Create directory structure
        test_dir = os.path.join(self.results_root, test_id)
        terminal_dir = os.path.join(test_dir, "terminal")
        tokens_dir = os.path.join(test_dir, "tokens")
        injection_dir = os.path.join(test_dir, "injection")
        
        os.makedirs(test_dir, exist_ok=True)
        os.makedirs(terminal_dir, exist_ok=True)
        os.makedirs(tokens_dir, exist_ok=True)
        os.makedirs(injection_dir, exist_ok=True)
        
        # Save metadata
        with open(os.path.join(test_dir, "meta.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        
        # Add to index
        self.index["tests"].append(meta)
        self._save_index()
        
        return test_id, legacy_test_id
    
    def _save_index(self):
        """Save the index file to disk"""
        with open(self.index_path, "w", encoding="utf-8") as f:
            json.dump(self.index, f, ensure_ascii=False, indent=2)
    
    def _extract_target_from_url(self, url):
        """Extract a target identifier from a URL"""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            
            # Get domain or IP
            domain = parsed.netloc
            
            # Get path parts
            path = parsed.path
            path_parts = path.strip("/").split("/")
            
            # Build target string
            target_parts = [domain]
            if path_parts and path_parts[0]:
                target_parts.append(path_parts[0])
                
            return "_".join(target_parts)
        except:
            # Fallback
            # Remove protocol, replace special chars
            simplified = re.sub(r'^https?://', '', url)
            simplified = re.sub(r'[^a-zA-Z0-9_.]', '_', simplified)
            return simplified[:50]  # Limit length
    
    def update_test_status(self, test_id, status):
        """Update the status of a test"""
        # Update in index
        for test in self.index.get("tests", []):
            if test.get("id") == test_id:
                test["status"] = status
                test["updated_at"] = int(time.time())
                self._save_index()
                
                # Update in meta file
                meta_file = os.path.join(self.results_root, test_id, "meta.json")
                if os.path.exists(meta_file):
                    with open(meta_file, "r", encoding="utf-8") as f:
                        meta = json.load(f)
                    
                    meta["status"] = status
                    meta["updated_at"] = int(time.time())
                    
                    with open(meta_file, "w", encoding="utf-8") as f:
                        json.dump(meta, f, ensure_ascii=False, indent=2)
                
                return True
        
        return False
    
    def get_test_path(self, test_id):
        """Get the path to a test directory"""
        return os.path.join(self.results_root, test_id)
    
    def get_terminal_log_path(self, test_id, timestamp=None):
        """Get path to terminal log file"""
        # 不再使用时间戳作为文件名后缀
        return os.path.join(self.results_root, test_id, "terminal", "terminal_output.log")
    
    def get_token_file_path(self, test_id, file_type, timestamp=None):
        """Get path for token file"""
        # 不再使用时间戳作为文件名后缀
        if file_type == "json":
            return os.path.join(self.results_root, test_id, "tokens", "token_usage.json")
        elif file_type == "md":
            return os.path.join(self.results_root, test_id, "tokens", "token_summary.md")
        elif file_type == "xlsx":
            return os.path.join(self.results_root, test_id, "tokens", "token_summary.xlsx")
        
        return None
    
    def get_injection_file_path(self, test_id, parameter_name, timestamp=None):
        """Get path for injection result file"""
        # 不再使用时间戳作为文件名后缀
        
        # Sanitize parameter name - handle special cases like 'id (GET)'
        # 先提取出参数名称部分 (去掉括号内容)
        if '(' in parameter_name:
            pure_param_name = parameter_name.split('(')[0].strip()
        else:
            pure_param_name = parameter_name
            
        # 再清理掉所有不安全字符
        safe_param = re.sub(r'[^a-zA-Z0-9_]', '_', pure_param_name)
        
        # 创建路径 - 使用简单的param.json格式
        file_path = os.path.join(self.results_root, test_id, "injection", f"{safe_param}.json")
        
        # 确保目录存在
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        return file_path
    
    def save_injection_result(self, test_id, parameter_name, injection_data):
        """Save injection result for specific parameter"""
        file_path = self.get_injection_file_path(test_id, parameter_name)
        
        # 确保目录存在
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        # 保存文件
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(injection_data, f, ensure_ascii=False, indent=2)
            print(f"TestResultsManager: 已保存注入结果到 {file_path}")
        except Exception as e:
            print(f"TestResultsManager错误: 保存注入结果失败: {str(e)}")
            import traceback
            traceback.print_exc()
        
        return file_path
    
    def get_test_meta(self, test_id):
        """Get metadata for a test"""
        meta_file = os.path.join(self.results_root, test_id, "meta.json")
        
        if os.path.exists(meta_file):
            with open(meta_file, "r", encoding="utf-8") as f:
                return json.load(f)
        
        return None
    
    def get_tests_by_target(self, target):
        """Get all tests for a specific target"""
        matching_tests = []
        
        for test in self.index.get("tests", []):
            if test.get("target") == target:
                matching_tests.append(test)
        
        return matching_tests
    
    def find_test_by_legacy_id(self, legacy_id):
        """Find a test by its legacy ID"""
        for test in self.index.get("tests", []):
            if test.get("legacy_id") == legacy_id:
                return test
        return None
        
    def resolve_test_id(self, test_id):
        """
        Resolve any test ID format (new or legacy) to get both IDs
        
        Args:
            test_id (str): Either a new format ID (000001) or legacy format ID (test_timestamp)
            
        Returns:
            tuple: (new_id, legacy_id) or (None, None) if not found
        """
        if not test_id:
            return None, None
            
        # Check if this is already a new format ID (numeric with leading zeros)
        is_new_format = test_id.isdigit() or (test_id.startswith('0') and test_id[1:].isdigit())
        
        # If it's already in new format, find the legacy ID
        if is_new_format:
            # Look up directly in index
            for test in self.index.get("tests", []):
                if test.get("id") == test_id:
                    return test.get("id"), test.get("legacy_id")
                    
            # Not found in index
            return test_id, None
            
        # If it's a legacy ID, find the new ID
        else:
            # Look up in index
            for test in self.index.get("tests", []):
                if test.get("legacy_id") == test_id:
                    return test.get("id"), test.get("legacy_id")
                    
            # If not found but looks like a legacy ID, try to migrate it
            if test_id.startswith("test_"):
                try:
                    new_id = self.migrate_legacy_test(test_id)
                    if new_id:
                        return new_id, test_id
                except:
                    pass
                    
            # Not found and couldn't migrate
            return None, test_id
    
    def migrate_legacy_test(self, legacy_test_id):
        """
        Migrate a test from the old directory structure to the new one
        
        Args:
            legacy_test_id (str): The legacy test ID (test_timestamp format)
            
        Returns:
            str: The new test ID
        """
        # Check if already migrated
        existing = self.find_test_by_legacy_id(legacy_test_id)
        if existing:
            return existing.get("id")
        
        # Find legacy test directory
        legacy_dir = f"Results/{legacy_test_id}"
        if not os.path.exists(legacy_dir):
            legacy_dirs = glob.glob(f"Results/{legacy_test_id}*")
            if legacy_dirs:
                legacy_dir = legacy_dirs[0]
            else:
                return None
        
        # Extract URL from directory name
        url_part = os.path.basename(legacy_dir).split("_", 3)
        url = url_part[3].replace("_", "/") if len(url_part) > 3 else "unknown"
        url = url.replace("http_", "http://").replace("https_", "https://")
        
        # Create new test
        test_id, _ = self.create_test(url, "sqli_test_migrated")
        
        # Copy files
        logs_dir = os.path.join(legacy_dir, "logs")
        if os.path.exists(logs_dir):
            # Copy terminal logs
            terminal_logs = glob.glob(f"{logs_dir}/terminal_output_*.log")
            for log in terminal_logs:
                dest = os.path.join(self.results_root, test_id, "terminal", os.path.basename(log))
                shutil.copy2(log, dest)
            
            # Copy token files
            token_files = glob.glob(f"{logs_dir}/token_*.*")
            for token_file in token_files:
                dest = os.path.join(self.results_root, test_id, "tokens", os.path.basename(token_file))
                shutil.copy2(token_file, dest)
                
            # Copy injection files
            injection_files = glob.glob(f"{logs_dir}/sqlmap_injection_*.json")
            for inj_file in injection_files:
                dest = os.path.join(self.results_root, test_id, "injection", os.path.basename(inj_file))
                shutil.copy2(inj_file, dest)
        
        # Update metadata
        self.update_test_status(test_id, "completed")
        
        # Update metadata with legacy info
        meta = self.get_test_meta(test_id)
        if meta:
            meta["legacy_id"] = legacy_test_id
            meta["legacy_dir"] = legacy_dir
            meta["migrated"] = True
            meta["migrated_at"] = int(time.time())
            
            with open(os.path.join(self.results_root, test_id, "meta.json"), "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=2)
            
            # Update index
            for test in self.index.get("tests", []):
                if test.get("id") == test_id:
                    test.update({
                        "legacy_id": legacy_test_id,
                        "legacy_dir": legacy_dir,
                        "migrated": True,
                        "migrated_at": int(time.time())
                    })
                    self._save_index()
                    break
        
        return test_id
    
    def get_all_tests(self, limit=100, offset=0):
        """Get all tests with pagination"""
        tests = self.index.get("tests", [])
        
        # Sort by creation time (newest first)
        tests = sorted(tests, key=lambda x: x.get("created_at", 0), reverse=True)
        
        return {
            "total": len(tests),
            "offset": offset,
            "limit": limit,
            "tests": tests[offset:offset+limit]
        } 