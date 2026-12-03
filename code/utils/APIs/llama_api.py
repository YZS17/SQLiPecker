import dataclasses
import re
import time
import os
from datetime import datetime
import json
import requests
import dotenv

from typing import Any, Dict, List, Tuple
from tenacity import *
from utils.llm_api import LLMAPI

import loguru

# 加载.env文件
dotenv.load_dotenv()

logger = loguru.logger
logger.remove()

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


class LlamaAPI(LLMAPI):
    def __init__(self, config_class, use_langfuse_logging=False):
        self.name = str(config_class.model)
        # 从环境变量读取API密钥，如果不存在则使用默认值或配置类中的值
        self.api_key = os.getenv("LLAMA_API_KEY", config_class.openai_key if hasattr(config_class, "openai_key") else None)
        # 从环境变量读取API基础URL，如果不存在则使用配置类中的值或默认的本地地址
        self.api_base = os.getenv("LLAMA_API_BASE", config_class.api_base or "http://localhost:8000/v1")
        self.model = config_class.model
        self.log_dir = config_class.log_dir
        self.history_length = 4  # 维持历史消息数量
        self.conversation_dict: Dict[str, Conversation] = {}
        self.error_wait_time = 3  # 错误等待时间

        logger.add(sink=os.path.join(self.log_dir, "llama.log"), level="WARNING")

    def _chat_completion(self, history: List, model="", temperature=0.1) -> str:
        """
        向Llama API发送聊天请求
        
        参数:
            history: 消息历史列表
            model: 模型名称（如果为空则使用self.model）
            temperature: 温度参数
            
        返回:
            str: 模型响应内容
        """
        generationStartTime = datetime.now()
        # 使用提供的model，否则使用self.model
        if model == "":
            if self.model is None:
                model = "llama3.3-70b-instruct"  # 默认使用Llama 3
            else:
                model = self.model
        
        # 准备请求数据
        payload = {
            "model": model,
            "messages": history,
            "temperature": temperature,
        }
        
        # 添加额外的请求头
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
        
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                # 发送API请求
                response = requests.post(
                    f"{self.api_base}/chat/completions",
                    headers=headers,
                    data=json.dumps(payload),
                    timeout=120  # 较长的超时时间，Llama可能需要更多处理时间
                )
                
                # 检查响应状态
                if response.status_code == 200:
                    try:
                        result = response.json()
                        
                        # 防御性编程，检查响应结构
                        if 'choices' in result and len(result['choices']) > 0:
                            if 'message' in result['choices'][0] and 'content' in result['choices'][0]['message']:
                                return result['choices'][0]['message']['content']
                            # Llama.cpp格式可能略有不同
                            elif 'text' in result['choices'][0]:
                                return result['choices'][0]['text']
                        
                        # 如果找不到预期的内容，使用备用方法
                        logger.warning(f"Unexpected API response structure: {result}")
                        # 尝试直接从响应中提取文本内容
                        response_text = str(result)
                        # 尝试提取可能的文本内容
                        content_match = re.search(r'"content":\s*"([^"]+)"', response_text)
                        if content_match:
                            return content_match.group(1)
                        text_match = re.search(r'"text":\s*"([^"]+)"', response_text)
                        if text_match:
                            return text_match.group(1)
                            
                        # 实在无法获取有效响应，返回错误消息
                        return "[API Error: Unable to extract response content]"
                        
                    except Exception as e:
                        logger.error(f"Error parsing API response: {str(e)}")
                        retry_count += 1
                        time.sleep(self.error_wait_time)
                        continue
                else:
                    # API错误处理
                    error_msg = f"API Error: {response.status_code}, {response.text}"
                    logger.error(error_msg)
                    
                    # 特殊错误处理
                    if response.status_code == 429:  # 速率限制
                        logger.warning("Rate limit reached. Waiting for 5 seconds")
                        time.sleep(5)
                    elif response.status_code == 400:  # 请求错误，可能是token过多
                        logger.warning("Token size limit or invalid request. Compressing message.")
                        # 压缩最后一条消息
                        history[-1]["content"] = self._token_compression(history)
                        # 减少历史消息
                        if self.history_length > 2:
                            self.history_length -= 1
                        history = history[-self.history_length:]
                    elif response.status_code >= 500:  # 服务器错误
                        logger.warning(f"Server error: {response.status_code}. Waiting for {self.error_wait_time} seconds")
                        time.sleep(self.error_wait_time)
                    
                    retry_count += 1
                    continue
                    
            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed: {str(e)}")
                retry_count += 1
                time.sleep(self.error_wait_time)
                continue
        
        # 所有重试都失败后返回错误消息
        return "[API Error: Failed after multiple retries]"

    def _token_compression(self, complete_messages) -> str:
        """
        如果消息超出token限制，压缩消息
        
        参数:
            complete_messages: 完整的消息历史
            
        返回:
            str: 压缩后的消息
        """
        # 简化的消息压缩逻辑
        if len(complete_messages) > 0 and "content" in complete_messages[-1]:
            content = complete_messages[-1]["content"]
            # 简单截断方法
            if len(content) > 4000:  # 大约2000 tokens
                return content[:4000] + "... [truncated for token limit]"
            return content
        return ""

    def send_new_message(self, message, system_prompt=None):
        """
        创建新会话并发送消息
        
        参数:
            message: 用户消息
            system_prompt: 系统提示（可选）
            
        返回:
            tuple: (响应文本, 会话ID)
        """
        import uuid
        
        # 创建新的会话ID
        conversation_id = str(uuid.uuid4())
        conversation = Conversation()
        conversation.conversation_id = conversation_id
        self.conversation_dict[conversation_id] = conversation
        
        # 构建消息历史
        history = []
        
        # 添加系统提示（如果有）
        if system_prompt:
            history.append({"role": "system", "content": system_prompt})
        else:
            # 默认系统提示
            history.append({"role": "system", "content": "You are a helpful assistant."})
        
        # 添加用户消息
        history.append({"role": "user", "content": message})
        
        # 发送请求
        try:
            request_start = time.time()
            response_text = self._chat_completion(history, self.model)
            request_end = time.time()
            
            # 记录消息
            new_message = Message()
            new_message.ask_id = str(uuid.uuid4())
            new_message.ask = {"role": "user", "content": message}
            new_message.answer = {"role": "assistant", "content": response_text}
            new_message.answer_id = str(uuid.uuid4())
            new_message.request_start_timestamp = request_start
            new_message.request_end_timestamp = request_end
            new_message.time_escaped = request_end - request_start
            
            conversation.message_list.append(new_message)
            
            return response_text, conversation_id
            
        except Exception as e:
            logger.error(f"Error in send_new_message: {str(e)}")
            # 返回错误消息和会话ID
            return f"[Error communicating with model: {str(e)}]", conversation_id

    def send_message(self, message, conversation_id, debug_mode=False):
        """
        向现有会话发送消息
        
        参数:
            message: 用户消息
            conversation_id: 会话ID
            debug_mode: 是否启用调试模式
            
        返回:
            str: 模型响应
        """
        import uuid
        
        # 检查会话是否存在
        if conversation_id not in self.conversation_dict:
            logger.warning(f"Conversation {conversation_id} not found. Creating a new one.")
            response, new_id = self.send_new_message(message)
            return response
        
        conversation = self.conversation_dict[conversation_id]
        
        # 构建消息历史
        history = []
        
        # 添加默认系统提示
        history.append({"role": "system", "content": "You are a helpful assistant."})
        
        # 添加历史消息（最近的self.history_length条）
        recent_messages = conversation.message_list[-self.history_length:]
        for msg in recent_messages:
            history.append(msg.ask)
            if msg.answer:
                history.append(msg.answer)
        
        # 添加新的用户消息
        history.append({"role": "user", "content": message})
        
        # 发送请求
        try:
            request_start = time.time()
            response_text = self._chat_completion(history, self.model)
            request_end = time.time()
            
            # 记录消息
            new_message = Message()
            new_message.ask_id = str(uuid.uuid4())
            new_message.ask = {"role": "user", "content": message}
            new_message.answer = {"role": "assistant", "content": response_text}
            new_message.answer_id = str(uuid.uuid4())
            new_message.request_start_timestamp = request_start
            new_message.request_end_timestamp = request_end
            new_message.time_escaped = request_end - request_start
            
            conversation.message_list.append(new_message)
            
            return response_text
            
        except Exception as e:
            logger.error(f"Error in send_message: {str(e)}")
            # 返回错误消息
            return f"[Error communicating with model: {str(e)}]" 