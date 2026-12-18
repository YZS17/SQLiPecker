import dataclasses
from rich.console import Console
import os
import sys
import dotenv

# 加载.env文件（更稳健：显式查找根目录 .env 并覆盖）
try:
    dotenv_path = dotenv.find_dotenv(usecwd=True)
    dotenv.load_dotenv(dotenv_path, override=True)
except Exception:
    # 兜底，不影响后续流程
    dotenv.load_dotenv(override=True)


@dataclasses.dataclass
class ChatGPTConfig:
    # if you're using chatGPT (not API), please use "text-davinci-002-render-sha"
    # if you're using API, you may configure based on your needs
    # model: str = "text-davinci-002-render-sha"
    model: str = ""

    # 从环境变量读取API基础URL
    api_base: str = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1/")
    log_dir: str = "logs"

    # 从环境变量读取API密钥
    openai_key = os.getenv("OPENAI_API_KEY", "")
    # set the user-agent below
    userAgent: str = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36"
    # set cookie below
    cookie: str = os.getenv("CHATGPT_COOKIE", None)


    error_wait_time: float = 20
    is_debugging: bool = False
    proxies: dict = dataclasses.field(
        default_factory=lambda: {
            "http": "",
            "https": "",
        }
    )
    #pinecone_api_key = os.getenv("PINECONE_API_KEY", None)
