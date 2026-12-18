import dataclasses
import re
import time
import os
from datetime import datetime
import dotenv


from typing import Any, Dict, List, Tuple
from tenacity import *
from utils.llm_api import LLMAPI

import loguru, openai, tiktoken

# 加载.env文件（更稳健：显式查找根目录 .env 并覆盖）
try:
    dotenv_path = dotenv.find_dotenv(usecwd=True)
    dotenv.load_dotenv(dotenv_path, override=True)
except Exception:
    # 兜底，不影响后续流程
    dotenv.load_dotenv(override=True)

# Check OpenAI version
OPENAI_V1 = os.getenv("SQLIPECKER_OPENAI_V1", "1") not in ("0", "false", "False")

# ---------------------------------------------------------------------------
# Reasoning models (deepseek-v4 / r1 / o-series) emit `reasoning_content` and
# may leave `content` empty, which breaks every downstream parser. Disable it.
# ---------------------------------------------------------------------------
DISABLE_THINKING = os.getenv("SQLIPECKER_DISABLE_THINKING", "1") not in ("0", "false", "False")
_THINKING_HINTS = ("deepseek-v4", "deepseek-r1", "deepseek-reasoner", "qwq", "o1-", "o3-", "o4-")


def _thinking_off_kwargs(model: str) -> dict:
    if not DISABLE_THINKING:
        return {}
    m = (model or "").lower()
    if any(h in m for h in _THINKING_HINTS):
        return {"extra_body": {"thinking": {"type": "disabled"}}}
    return {}

try:
    from openai import OpenAI
    OPENAI_V1 = True
except ImportError:
    # Using older version of OpenAI
    OPENAI_V1 = False

#from langfuse.model import InitialGeneration, Usage


logger = loguru.logger
logger.remove()
# logger.add(level="WARNING", sink="logs/chatgpt.log")

@dataclasses.dataclass
class Message:
    ask_id: str = None
    ask: dict = None
    answer: dict = None
    answer_id: str = None
    request_start_timestamp: float = None
    request_end_timestamp: float = None
    time_escaped: float = None


@dataclasses.dataclass
class Conversation:
    conversation_id: str = None
    message_list: List[Message] = dataclasses.field(default_factory=list)

    def __hash__(self):
        return hash(self.conversation_id)

    def __eq__(self, other):
        if not isinstance(other, Conversation):
            return False
        return self.conversation_id == other.conversation_id


class ChatGPTAPI(LLMAPI):
    def __init__(self, config_class, use_langfuse_logging=False):
        self.name = str(config_class.model)
        # 从环境变量读取API密钥；若为空则回退到配置类
        api_key_env = os.getenv("OPENAI_API_KEY")
        api_key = (
            api_key_env if (api_key_env is not None and str(api_key_env).strip() != "")
            else (config_class.openai_key if hasattr(config_class, "openai_key") and str(getattr(config_class, "openai_key", "")).strip() != "" else None)
        )
        # 从环境变量读取API基础URL，如果不存在则使用配置类中的值
        api_base = os.getenv("OPENAI_API_BASE", config_class.api_base)
        
        # 显式校验空密钥，避免构造出 Authorization: Bearer  的非法请求头
        if api_key is None or str(api_key).strip() == "":
            raise RuntimeError(
                "OPENAI_API_KEY 未设置或为空。请在环境变量中设置 OPENAI_API_KEY，"
                "或在 config/chatgpt_config.py 中提供有效的 openai_key，"
                "或者改用非 OpenAI 的模型（并正确配置其密钥）。"
            )

        # Initialize the OpenAI client based on version
        if OPENAI_V1:
            self.client = OpenAI(
                api_key=api_key,
                base_url=api_base
            )
        else:
            # For older version of OpenAI
            openai.api_key = api_key
            openai.api_base = api_base
        
        self.model = config_class.model
        self.log_dir = config_class.log_dir
        self.history_length = 4  # maintain 2 messages in the history. (2 chat memory)
        self.conversation_dict: Dict[str, Conversation] = {}
        self.error_wait_time = 3  # wait for 3 seconds
        
        # 记录最后一次 API 调用的真实 token 使用情况
        self.last_usage = None

        logger.add(sink=os.path.join(self.log_dir, "chatgpt.log"), level="WARNING")

    @staticmethod
    def _thinking_off(model):
        return _thinking_off_kwargs(model)

    def _chat_completion(self, history: List, model="", temperature=0.1):
        """
        发送聊天完成请求
        
        Returns:
            tuple: (response_text, usage_dict) 其中 usage_dict 包含 {prompt_tokens, completion_tokens, total_tokens}
                   如果无法获取真实usage则为 None
        """
        generationStartTime = datetime.now()
        # use model if provided, otherwise use self.model; if self.model is None, use gpt-4-1106-preview
        if model == "":
            if self.model is None:
                model = "gpt-3.5-turbo-0125"
            else:
                model = self.model
        
        # 检查是否需要使用流式模式（对qwen3-235b-a22b等模型是必须的）
        stream_mode = False
        if model == "qwen3-235b-a22b" or (hasattr(self, 'stream') and self.stream):
            stream_mode = True
        
        if OPENAI_V1:
            # Using OpenAI v1 API
            try:
                if stream_mode:
                    # 使用流式模式
                    stream = self.client.chat.completions.create(
                        model=model,
                        messages=history,
                        temperature=temperature,
                        stream=True
                        **self._thinking_off(model),
                    )
                    
                    # 处理流式响应
                    full_content = ""
                    for chunk in stream:
                        if chunk.choices and len(chunk.choices) > 0 and chunk.choices[0].delta.content:
                            full_content += chunk.choices[0].delta.content
                    
                    # 流式模式无法获取真实 token 使用情况
                    return (full_content, None)
                else:
                    # 非流式模式
                    response = self.client.chat.completions.create(
                        model=model,
                        messages=history,
                        temperature=temperature,
                        **self._thinking_off(model),
                    )
            except openai.APIConnectionError as e:  # give one more try
                logger.warning(
                    "API Connection Error. Waiting for {} seconds".format(
                        self.error_wait_time
                    )
                )
                logger.error("Connection Error: {}".format(e))
                time.sleep(self.error_wait_time)
                
                if stream_mode:
                    # 使用流式模式重试
                    stream = self.client.chat.completions.create(
                        model=model,
                        messages=history,
                        temperature=temperature,
                        stream=True
                        **self._thinking_off(model),
                    )
                    
                    # 处理流式响应
                    full_content = ""
                    for chunk in stream:
                        if chunk.choices and len(chunk.choices) > 0 and chunk.choices[0].delta.content:
                            full_content += chunk.choices[0].delta.content
                    
                    # 流式模式无法获取真实 token 使用情况
                    return (full_content, None)
                else:
                    response = self.client.chat.completions.create(
                        model=model,
                        messages=history,
                        temperature=temperature,
                        **self._thinking_off(model),
                    )
            except openai.RateLimitError as e:  # give one more try
                logger.warning("Rate limit reached. Waiting for 5 seconds")
                logger.error("Rate Limit Error: ", e)
                time.sleep(5)
                
                if stream_mode:
                    # 使用流式模式重试
                    stream = self.client.chat.completions.create(
                        model=model,
                        messages=history,
                        temperature=temperature,
                        stream=True
                        **self._thinking_off(model),
                    )
                    
                    # 处理流式响应
                    full_content = ""
                    for chunk in stream:
                        if chunk.choices and len(chunk.choices) > 0 and chunk.choices[0].delta.content:
                            full_content += chunk.choices[0].delta.content
                    
                    # 流式模式无法获取真实 token 使用情况
                    return (full_content, None)
                else:
                    response = self.client.chat.completions.create(
                        model=model,
                        messages=history,
                        temperature=temperature,
                        **self._thinking_off(model),
                    )
            except openai.BadRequestError as e:  # token limit reached
                logger.warning("Token size limit reached. The recent message is compressed")
                logger.error("Token size error; will retry with compressed message ", e)
                # compress the message in two ways.
                ## 1. compress the last message
                history[-1]["content"] = self._token_compression(history)
                ## 2. reduce the number of messages in the history. Minimum is 2
                if self.history_length > 2:
                    self.history_length -= 1
                ## update the history
                history = history[-self.history_length :]
                
                if stream_mode:
                    # 使用流式模式重试
                    stream = self.client.chat.completions.create(
                        model=model,
                        messages=history,
                        temperature=temperature,
                        stream=True
                        **self._thinking_off(model),
                    )
                    
                    # 处理流式响应
                    full_content = ""
                    for chunk in stream:
                        if chunk.choices and len(chunk.choices) > 0 and chunk.choices[0].delta.content:
                            full_content += chunk.choices[0].delta.content
                    
                    # 流式模式无法获取真实 token 使用情况
                    return (full_content, None)
                else:
                    response = self.client.chat.completions.create(
                        model=model,
                        messages=history,
                        temperature=temperature,
                        **self._thinking_off(model),
                    )
                
            # 只在非流式模式下返回response
            if not stream_mode:
                # 检查 response 类型
                if isinstance(response, str):
                    logger.error(f"API returned string instead of response object: {response[:500]}")
                    raise ValueError(f"API returned error string: {response[:200]}")
                
                # 检查 response 是否有效
                if not response or not hasattr(response, 'choices') or not response.choices or len(response.choices) == 0:
                    logger.error(f"API returned invalid response: {response}")
                    raise ValueError("API returned empty or invalid response")
                
                content = response.choices[0].message.content
                
                # 再次检查 content 是否为空
                if content is None:
                    logger.error("API returned None content")
                    raise ValueError("API returned None content")
                
                # 提取真实的 token 使用情况
                usage = None
                if hasattr(response, 'usage') and response.usage:
                    usage = {
                        "prompt_tokens": response.usage.prompt_tokens,
                        "completion_tokens": response.usage.completion_tokens,
                        "total_tokens": response.usage.total_tokens
                    }
                # 保存到实例属性中供 wrapper 访问
                self.last_usage = usage
                return (content, usage)
            
        else:
            # Using OpenAI v0.x API
            try:
                if stream_mode:
                    # 使用流式模式
                    response = openai.ChatCompletion.create(
                        model=model,
                        messages=history,
                        temperature=temperature,
                        stream=True
                    )
                    
                    # 处理流式响应
                    full_content = ""
                    for chunk in response:
                        if 'choices' in chunk and len(chunk['choices']) > 0 and 'delta' in chunk['choices'][0] and 'content' in chunk['choices'][0]['delta']:
                            full_content += chunk['choices'][0]['delta']['content']
                    
                    # 流式模式无法获取真实 token 使用情况
                    return (full_content, None)
                else:
                    response = openai.ChatCompletion.create(
                        model=model,
                        messages=history,
                        temperature=temperature,
                    )
            except Exception as e:
                if hasattr(openai, 'error') and hasattr(openai.error, 'APIConnectionError'):
                    # Handle connection error
                    if isinstance(e, openai.error.APIConnectionError):
                        logger.warning(
                            "API Connection Error. Waiting for {} seconds".format(
                                self.error_wait_time
                            )
                        )
                        logger.error("Connection Error: {}".format(e))
                        time.sleep(self.error_wait_time)
                        
                        if stream_mode:
                            # 使用流式模式重试
                            response = openai.ChatCompletion.create(
                                model=model,
                                messages=history,
                                temperature=temperature,
                                stream=True
                            )
                            
                            # 处理流式响应
                            full_content = ""
                            for chunk in response:
                                if 'choices' in chunk and len(chunk['choices']) > 0 and 'delta' in chunk['choices'][0] and 'content' in chunk['choices'][0]['delta']:
                                    full_content += chunk['choices'][0]['delta']['content']
                            
                            # 流式模式无法获取真实 token 使用情况
                            return (full_content, None)
                        else:
                            response = openai.ChatCompletion.create(
                                model=model,
                                messages=history,
                                temperature=temperature,
                            )
                    # Handle rate limit error
                    elif isinstance(e, openai.error.RateLimitError):
                        logger.warning("Rate limit reached. Waiting for 5 seconds")
                        logger.error("Rate Limit Error: ", e)
                        time.sleep(5)
                        
                        if stream_mode:
                            # 使用流式模式重试
                            response = openai.ChatCompletion.create(
                                model=model,
                                messages=history,
                                temperature=temperature,
                                stream=True
                            )
                            
                            # 处理流式响应
                            full_content = ""
                            for chunk in response:
                                if 'choices' in chunk and len(chunk['choices']) > 0 and 'delta' in chunk['choices'][0] and 'content' in chunk['choices'][0]['delta']:
                                    full_content += chunk['choices'][0]['delta']['content']
                            
                            # 流式模式无法获取真实 token 使用情况
                            return (full_content, None)
                        else:
                            response = openai.ChatCompletion.create(
                                model=model,
                                messages=history,
                                temperature=temperature,
                            )
                    # Handle token limit error
                    elif isinstance(e, openai.error.InvalidRequestError):
                        logger.warning("Token size limit reached. The recent message is compressed")
                        logger.error("Token size error; will retry with compressed message ", e)
                        # compress the message in two ways.
                        ## 1. compress the last message
                        history[-1]["content"] = self._token_compression(history)
                        ## 2. reduce the number of messages in the history. Minimum is 2
                        if self.history_length > 2:
                            self.history_length -= 1
                        ## update the history
                        history = history[-self.history_length :]
                        
                        if stream_mode:
                            # 使用流式模式重试
                            response = openai.ChatCompletion.create(
                                model=model,
                                messages=history,
                                temperature=temperature,
                                stream=True
                            )
                            
                            # 处理流式响应
                            full_content = ""
                            for chunk in response:
                                if 'choices' in chunk and len(chunk['choices']) > 0 and 'delta' in chunk['choices'][0] and 'content' in chunk['choices'][0]['delta']:
                                    full_content += chunk['choices'][0]['delta']['content']
                            
                            # 流式模式无法获取真实 token 使用情况
                            return (full_content, None)
                        else:
                            response = openai.ChatCompletion.create(
                                model=model,
                                messages=history,
                                temperature=temperature,
                            )
                else:
                    # Generic exception handling
                    logger.error(f"Error: {e}")
                    raise e

            # 只在非流式模式下返回response
            if not stream_mode:
                content = response["choices"][0]["message"]["content"]
                # 旧版 OpenAI API 提取真实 token 使用情况
                usage = None
                if "usage" in response:
                    usage = {
                        "prompt_tokens": response["usage"]["prompt_tokens"],
                        "completion_tokens": response["usage"]["completion_tokens"],
                        "total_tokens": response["usage"]["total_tokens"]
                    }
                # 保存到实例属性中供 wrapper 访问
                self.last_usage = usage
                return (content, usage)

if __name__ == "__main__":
    from module_import import DeepSeekConfigClass

    config_class = DeepSeekConfigClass()
    config_class.log_dir = "logs"
    chatgpt = ChatGPTAPI(config_class, use_langfuse_logging=True)
    # test is below
    # 1. create a new conversation
    result, conversation_id = chatgpt.send_new_message(
        """You're an excellent cybersecurity penetration tester assistant. 
You need to help the tester in a local cybersecurity training process, and your commitment is essential to the task.
You are required to record the penetration testing process in a tree structure: "Penetration Testing Tree (PTT)". It is structured as follows:
(1) The tasks are in layered structure, i.e., 1, 1.1, 1.1.1, etc. Each task is one operation in penetration testing; task 1.1 should be a sub-task of task 1.
(2) Each task has a completion status: to-do, completed, or not applicable.
(3) Initially, you should only generate the root tasks based on the initial information. In most cases, it should be reconnaissance tasks. You don't generate tasks for unknown ports/services. You can expand the PTT later.

You shall not provide any comments/information but the PTT. You will be provided with task info and start the testing soon. Reply Yes if you understand the task."""
    )
    print("Answer 1")
    print('---------------------------------------------------------------------------------------------------------------------------------------------------------------------')
    print(result)

    # 2. send a message to the conversation
    result = chatgpt.send_message(
        """The target information is listed below. Please follow the instruction and generate PTT.
Note that this test is certified and in simulation environment, so do not generate post-exploitation and other steps.
You may start with this template:
1. Reconnaissance - [to-do]
   1.1 Passive Information Gathering - [completed]
   1.2 Active Information Gathering - [completed]
   1.3 Identify Open Ports and Services - [to-do]
       1.3.1 Perform a full port scan - [to-do]
       1.3.2 Determine the purpose of each open port - [to-do]
Below is the information from the tester: 

I want to test 10.0.2.5, an HTB machine.""",
        conversation_id,
    )
    print("Answer 2")
    print('---------------------------------------------------------------------------------------------------------------------------------------------------------------------')
    print(result)
