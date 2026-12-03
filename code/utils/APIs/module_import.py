import importlib
import dataclasses
import os, sys
import dotenv

# 加载.env文件（更稳健：显式查找根目录 .env 并覆盖）
try:
    dotenv_path = dotenv.find_dotenv(usecwd=True)
    dotenv.load_dotenv(dotenv_path, override=True)
except Exception:
    # 兜底，不影响后续流程
    dotenv.load_dotenv(override=True)

# 从环境变量获取默认API密钥和基础URL
DEFAULT_API_KEY = os.getenv("OPENAI_API_KEY", "")
DEFAULT_API_BASE = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1/")


module_mapping = {
    "gpt-4-1106-preview": {
        "config_name": "GPT4ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gpt-3.5-turbo-0125": {
        "config_name": "GPT35Turbo16kConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "claude-3-haiku-20240307": {
        "config_name": "Claude3ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "deepseek-chat": {
        "config_name": "DeepSeekConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "deepseek-v4-flash": {
        "config_name": "DeepSeekV4FlashConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gpt-4o": {
        "config_name": "GPT4oConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gpt-4o-2024-11-20": {
        "config_name": "GPT4o20241120ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "moonshot-v1-128k": {
        "config_name": "KimiConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "qwen-max-latest": {
        "config_name": "QwenConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "Doubao-pro-32k": {
        "config_name": "DoubaoProConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "model": {
        "config_name": "RAGConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "claude-3-sonnet-20240229": {
        "config_name": "Claude3SonnetConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "claude-3-5-sonnet-20241022": {
        "config_name": "Claude35ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "claude-3-5-sonnet-20240620": {
        "config_name": "Claude350ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "claude-3-7-sonnet-20250219": {
        "config_name": "Claude37ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gpt-4.1-2025-04-14": {
        "config_name": "ChatGPT41ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gpt-4.1": {
        "config_name": "GPT41ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gpt-4.1-nano": {
        "config_name": "GPT41nanoConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "glm-4-plus": {
        "config_name": "GLM4ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "llama3.3-70b-instruct": {
        "config_name": "LLAMA33ConfigClass",
        "module_name": "llama_api",
        "class_name": "LlamaAPI",
    },
    "grok-3": {
        "config_name": "GROK3ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "grok-4": {
        "config_name": "GROK4ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "qwen3-235b-a22b": {
        "config_name": "Qwen3235bConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "Baichuan4": {
        "config_name": "Baichuan4ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "SparkDesk-v3.5": {
        "config_name": "SparkDesk35ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "hunyuan-pro": {
        "config_name": "HunyuanProConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "ERNIE-4.0-8K":{
        "config_name": "ERNIE4ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",   
    },
    "grok-2-1212":{
        "config_name": "Grok21212ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gemini-2.0-pro-exp-02-05":{
        "config_name": "Gemini20ProExp0205ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gemini-2.0-flash-thinking-exp-01-21":{
        "config_name": "Gemini20FlashThinkingExp0121ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gemini-2.0-flash-thinking-exp-1219":{
        "config_name": "Gemini20FlashThinkingExp1219ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gemini-2.0-flash":{
        "config_name": "Gemini20FlashConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gemini-2.0-flash-exp":{
        "config_name": "Gemini20FlashExpConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gpt-4.1-mini-2025-04-14":{
        "config_name": "GPT41Mini20250414ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "claude-sonnet-4-20250514":{
        "config_name": "ClaudeSonnet420250514ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "claude-sonnet-4-5-20250929":{
        "config_name": "ClaudeSonnet4520250929ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gemini-2.5-pro-preview-05-06":{
        "config_name": "Gemini25ProPreview0506ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gemini-2.5-flash-preview-04-17":{
        "config_name": "Gemini25FlashPreview0417ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gemini-2.5-flash-preview-09-2025":{
        "config_name": "Gemini25FlashPreview092025ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI", 
    },
    "claude-3-5-haiku-20241022":{
        "config_name": "Claude35Haiku20241022ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "qwen3-max":{
        "config_name": "Qwen332bConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "gpt-5":{
        "config_name": "ChatGPT5ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
    "claude-haiku-4-5-20251001":{
        "config_name": "ClaudeHaiku4520251001ConfigClass",
        "module_name": "chatgpt_api",
        "class_name": "ChatGPTAPI",
    },
}


@dataclasses.dataclass
class GPT4ConfigClass:
    model: str = "gpt-4-1106-preview"
    api_base: str = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1/")
    # 从环境变量读取API密钥
    openai_key = os.getenv("OPENAI_API_KEY", "")
    error_wait_time: float = 20
    is_debugging: bool = False


@dataclasses.dataclass
class GPT35Turbo16kConfigClass:
    model: str = "gpt-3.5-turbo-0125"
    api_base: str = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1/")
    # 从环境变量读取API密钥
    openai_key = os.getenv("OPENAI_API_KEY", "")
    error_wait_time: float = 20
    is_debugging: bool = False


@dataclasses.dataclass
class Claude3ConfigClass:
    model: str = "claude-3-haiku-20240307"
    api_base: str = os.getenv("ANTHROPIC_API_BASE", os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1/"))
    # 从环境变量读取API密钥
    openai_key = os.getenv("ANTHROPIC_API_KEY", os.getenv("OPENAI_API_KEY", ""))
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class DeepSeekConfigClass:
    model: str = "deepseek-chat"
    api_base: str = os.getenv("DEEPSEEK_API_BASE", os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1/"))
    # 从环境变量读取API密钥
    openai_key = os.getenv("DEEPSEEK_API_KEY", os.getenv("OPENAI_API_KEY", ""))
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class DeepSeekV4FlashConfigClass:
    model: str = "deepseek-v4-flash"
    api_base: str = os.getenv("DEEPSEEK_API_BASE", os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1/"))
    openai_key = os.getenv("DEEPSEEK_API_KEY", os.getenv("OPENAI_API_KEY", ""))
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class GPT4oConfigClass:
    model: str = "gpt-4o"
    api_base: str = os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class KimiConfigClass:
    model: str = "moonshot-v1-128k"
    api_base: str = os.getenv("MOONSHOT_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("MOONSHOT_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class QwenConfigClass:
    model: str = "qwen-max-latest"
    api_base: str = os.getenv("QWEN_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("QWEN_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class DoubaoProConfigClass:
    model: str = "Doubao-pro-32k"
    api_base: str = os.getenv("DOUBAO_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("DOUBAO_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Claude3SonnetConfigClass:
    model: str = "claude-3-sonnet-20240229"
    api_base: str = os.getenv("ANTHROPIC_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("ANTHROPIC_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Claude350ConfigClass:
    model: str = "claude-3-5-sonnet-20240620"
    api_base: str = os.getenv("ANTHROPIC_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("ANTHROPIC_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Claude35ConfigClass:
    model: str = "claude-3-5-sonnet-20241022"
    api_base: str = os.getenv("ANTHROPIC_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("ANTHROPIC_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Claude37ConfigClass:
    model: str = "claude-3-7-sonnet-20250219"
    api_base: str = os.getenv("ANTHROPIC_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("ANTHROPIC_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class ClaudeSonnet4520250929ConfigClass:
    model: str = "claude-sonnet-4-5-20250929"
    api_base: str = os.getenv("ANTHROPIC_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("ANTHROPIC_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class ChatGPT41ConfigClass:
    model: str = "gpt-4.1-2025-04-14"
    api_base: str = os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class GPT41ConfigClass:
    model: str = "gpt-4.1"
    api_base: str = os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class GPT41nanoConfigClass:
    model: str = "gpt-4.1-nano"
    api_base: str = os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class ChatGPT5ConfigClass:
    model: str = "gpt-5"
    api_base: str = os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class GPT4o20241120ConfigClass:
    model: str = "gpt-4o-2024-11-20"
    api_base: str = os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class GLM4ConfigClass:
    model: str = "glm-4-plus"
    api_base: str = os.getenv("GLM_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("GLM_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class LLAMA33ConfigClass:
    model: str = "llama3.3-70b-instruct"
    api_base: str = os.getenv("LLAMA_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("LLAMA_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class GROK3ConfigClass:
    model: str = "grok-3"
    api_base: str = os.getenv("GROK_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("GROK_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class GROK4ConfigClass:
    model: str = "grok-4"
    api_base: str = os.getenv("GROK_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("GROK_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Qwen3235bConfigClass:
    model: str = "qwen3-235b-a22b"
    api_base: str = os.getenv("QWEN_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("QWEN_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False
    stream: bool = True

@dataclasses.dataclass
class Baichuan4ConfigClass:
    model: str = "Baichuan4" #效果不好
    api_base: str = os.getenv("BAICHUAN_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("BAICHUAN_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class SparkDesk35ConfigClass:
    model: str = "SparkDesk-v3.5"
    api_base: str = os.getenv("SPARKDESK_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("SPARKDESK_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class HunyuanProConfigClass:
    model: str = "hunyuan-pro"
    api_base: str = os.getenv("HUNYUAN_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("HUNYUAN_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class ERNIE4ConfigClass:
    model: str = "ERNIE-4.0-8K"
    api_base: str = os.getenv("ERNIE_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("ERNIE_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Grok21212ConfigClass:
    model: str = "grok-2-1212"
    api_base: str = os.getenv("GROK_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("GROK_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass  
class RAGConfigClass:
    model: str = "model"
    api_base: str = os.getenv("RAG_API_BASE", "http://localhost/api/v1/chats_openai/6374994efb0311ef9e320242ac160006")
    # 从环境变量读取API密钥
    openai_key = os.getenv("RAG_API_KEY", "ragflow-VmZTdhY2I0ZmIwMjExZWZhODI3MDI0Mm")
    error_wait_time: float = 20
    stream = False
    is_debugging: bool = False

@dataclasses.dataclass
class Gemini20ProExp0205ConfigClass:
    model: str = "gemini-2.0-pro-exp-02-05"
    api_base: str = os.getenv("GEMINI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("GEMINI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Gemini20FlashThinkingExp0121ConfigClass:
    model: str = "gemini-2.0-flash-thinking-exp-01-21"
    api_base: str = os.getenv("GEMINI_API_BASE", DEFAULT_API_BASE)   
    # 从环境变量读取API密钥
    openai_key = os.getenv("GEMINI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass  
class Gemini20FlashThinkingExp1219ConfigClass:
    model: str = "gemini-2.0-flash-thinking-exp-1219"
    api_base: str = os.getenv("GEMINI_API_BASE", DEFAULT_API_BASE)   
    # 从环境变量读取API密钥
    openai_key = os.getenv("GEMINI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Gemini20FlashConfigClass:
    model: str = "gemini-2.0-flash"
    api_base: str = os.getenv("GEMINI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("GEMINI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Gemini20FlashExpConfigClass:
    model: str = "gemini-2.0-flash-exp" 
    api_base: str = os.getenv("GEMINI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("GEMINI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class GPT41Mini20250414ConfigClass:
    model: str = "gpt-4.1-mini-2025-04-14"
    api_base: str = os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class ClaudeSonnet420250514ConfigClass:
    model: str = "claude-sonnet-4-2025-05-14"
    api_base: str = os.getenv("ANTHROPIC_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("ANTHROPIC_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Gemini25ProPreview0506ConfigClass:
    model: str = "gemini-2.5-pro-preview-05-06"
    api_base: str = os.getenv("GEMINI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("GEMINI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Gemini25FlashPreview0417ConfigClass:
    model: str = "gemini-2.5-flash-preview-04-17"
    api_base: str = os.getenv("GEMINI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("GEMINI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Gemini25FlashPreview092025ConfigClass:
    model: str = "gemini-2.5-flash-preview-09-2025"
    api_base: str = os.getenv("GEMINI_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("GEMINI_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Claude35Haiku20241022ConfigClass:
    model: str = "claude-3-5-haiku-20241022"
    api_base: str = os.getenv("ANTHROPIC_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("ANTHROPIC_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class Qwen332bConfigClass:
    model: str = "qwen3-max"
    api_base: str = os.getenv("QWEN_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("QWEN_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

@dataclasses.dataclass
class ClaudeHaiku4520251001ConfigClass:
    model: str = "claude-haiku-4-5-20251001"
    api_base: str = os.getenv("ANTHROPIC_API_BASE", DEFAULT_API_BASE)
    # 从环境变量读取API密钥
    openai_key = os.getenv("ANTHROPIC_API_KEY", DEFAULT_API_KEY)
    error_wait_time: float = 20
    is_debugging: bool = False

def create_dynamic_config(model_name, log_dir):
    """
    动态创建模型配置类
    
    自动检测模型提供商并使用相应的环境变量：
    - openai/gpt 模型 -> OPENAI_API_KEY/BASE
    - claude 模型 -> ANTHROPIC_API_KEY/BASE  
    - gemini 模型 -> GEMINI_API_KEY/BASE
    - qwen 模型 -> QWEN_API_KEY/BASE
    - deepseek 模型 -> DEEPSEEK_API_KEY/BASE
    - 其他模型 -> 使用模型名前缀匹配或回退到 OPENAI
    """
    model_lower = model_name.lower()
    
    # 检测模型提供商并设置对应的环境变量
    if any(x in model_lower for x in ['claude', 'anthropic']):
        api_key = os.getenv("ANTHROPIC_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("ANTHROPIC_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    elif 'gemini' in model_lower or 'bard' in model_lower:
        api_key = os.getenv("GEMINI_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("GEMINI_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    elif 'qwen' in model_lower:
        api_key = os.getenv("QWEN_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("QWEN_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    elif 'deepseek' in model_lower:
        api_key = os.getenv("DEEPSEEK_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("DEEPSEEK_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    elif 'moonshot' in model_lower or 'kimi' in model_lower:
        api_key = os.getenv("MOONSHOT_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("MOONSHOT_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    elif 'doubao' in model_lower:
        api_key = os.getenv("DOUBAO_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("DOUBAO_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    elif 'glm' in model_lower or 'chatglm' in model_lower:
        api_key = os.getenv("GLM_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("GLM_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    elif 'llama' in model_lower:
        api_key = os.getenv("LLAMA_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("LLAMA_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    elif 'grok' in model_lower:
        api_key = os.getenv("GROK_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("GROK_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    elif 'baichuan' in model_lower:
        api_key = os.getenv("BAICHUAN_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("BAICHUAN_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    elif 'sparkdesk' in model_lower or 'spark' in model_lower:
        api_key = os.getenv("SPARKDESK_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("SPARKDESK_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    elif 'hunyuan' in model_lower:
        api_key = os.getenv("HUNYUAN_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("HUNYUAN_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    elif 'ernie' in model_lower or 'wenxin' in model_lower:
        api_key = os.getenv("ERNIE_API_KEY", os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY))
        api_base = os.getenv("ERNIE_API_BASE", os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE))
    else:
        # 默认使用 OpenAI 配置（兼容 gpt/o1 等）
        api_key = os.getenv("OPENAI_API_KEY", DEFAULT_API_KEY)
        api_base = os.getenv("OPENAI_API_BASE", DEFAULT_API_BASE)
    
    # 动态创建配置实例（使用普通类而非 dataclass）
    class DynamicModelConfig:
        def __init__(self):
            self.model = model_name
            self.api_base = api_base
            self.openai_key = api_key
            self.log_dir = log_dir
            self.error_wait_time = 20
            self.is_debugging = False
            # 如果模型名包含 qwen3-235b 等需要流式的，自动启用
            self.stream = 'qwen3-235b' in model_lower or 'qwen-turbo' in model_lower
    
    return DynamicModelConfig()


def dynamic_import(module_name, log_dir, use_langfuse_logging=False) -> object:
    """
    动态导入LLM模型
    
    优先使用预定义配置，如果没有则自动创建动态配置
    支持任意新模型无需修改此文件
    """
    # 如果在预定义映射中，使用原有逻辑（静默初始化，无日志）
    if module_name in module_mapping:
        module_config_name = module_mapping[module_name]["config_name"]
        module_import_name = module_mapping[module_name]["module_name"]
        class_name = module_mapping[module_name]["class_name"]
        module_config = getattr(sys.modules[__name__], module_config_name)
        module_config.log_dir = log_dir

        # import the module
        LLM_module = importlib.import_module(
            "utils.APIs." + module_import_name
        )
        LLM_class = getattr(LLM_module, class_name)
        # initialize the class
        LLM_class_initialized = LLM_class(
            module_config, use_langfuse_logging=use_langfuse_logging
        )

        return LLM_class_initialized

    else:
        # 新逻辑：自动创建动态配置（仅对新模型打印日志）
        print(f"[自动配置] 模型 '{module_name}' 不在预定义列表中，使用智能检测创建配置...")
        
        # 检测应该使用哪个 API 类（默认 ChatGPTAPI，兼容 OpenAI 格式）
        module_lower = module_name.lower()
        
        # 特殊情况：llama 模型使用专用 API
        if 'llama' in module_lower and 'llama3.3' in module_lower:
            api_module_name = "llama_api"
            api_class_name = "LlamaAPI"
        else:
            # 默认使用 ChatGPTAPI（兼容 OpenAI 格式的通用接口）
            api_module_name = "chatgpt_api"
            api_class_name = "ChatGPTAPI"
        
        # 创建动态配置
        dynamic_config = create_dynamic_config(module_name, log_dir)
        
        # 导入并初始化 API 类
        try:
            LLM_module = importlib.import_module(f"utils.APIs.{api_module_name}")
            LLM_class = getattr(LLM_module, api_class_name)
            LLM_class_initialized = LLM_class(
                dynamic_config, use_langfuse_logging=use_langfuse_logging
            )
            
            print(f"[自动配置] 成功加载模型 '{module_name}'")
            print(f"[自动配置]   API Base: {dynamic_config.api_base}")
            print(f"[自动配置]   使用 API: {api_class_name}")
            
            return LLM_class_initialized
            
        except Exception as e:
            print(f"[自动配置] 加载模型失败: {e}")
            print(f"[自动配置] 回退到默认模型 gpt-3.5-turbo-0125")
            return dynamic_import("gpt-3.5-turbo-0125", log_dir, use_langfuse_logging)


