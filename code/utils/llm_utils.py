"""
Large Language Model (LLM) 工具函数
提供与LLM交互的便捷函数
"""
import time
import logging
from typing import Optional, Any, Dict, List, Union

def get_completion_with_prompt(prompt: str, model: Any, temperature: float = 0.7, max_retries: int = 2, owner: str = None) -> str:
    """
    使用给定的提示词向LLM请求完成，并处理可能的错误
    
    参数:
        prompt: 发送给模型的提示词
        model: LLM模型实例
        temperature: 生成多样性参数 (0-1)
        max_retries: 遇到错误时的最大重试次数
        owner: 指定该调用归属的智能体名称，如果设置，token只计入该智能体
    
    返回:
        str: 模型的响应文本
    """
    logger = logging.getLogger("llm_utils")
    
    # 设置线程本地存储，标记当前调用的所有者
    # 这样底层的token计数机制可以知道应该将token计入哪个智能体
    if owner:
        if hasattr(model, '_current_llm_owner'):
            model._current_llm_owner = owner
        
    retries = 0
    while retries <= max_retries:
        try:
            # 尝试向模型发送消息
            result = model.send_new_message(prompt)
            
            # 模型可能返回元组(response, session_id)或直接返回response
            response = result[0] if isinstance(result, tuple) else result
            
            # 清除owner标记，恢复默认token计数行为
            if owner and hasattr(model, '_current_llm_owner'):
                model._current_llm_owner = None
                
            if response and len(response.strip()) > 0:
                return response.strip()
            else:
                logger.warning("模型返回了空响应")
                retries += 1
                time.sleep(1)  # 短暂延迟后重试
                
        except Exception as e:
            # 确保无论是否发生异常，都清除owner标记
            if owner and hasattr(model, '_current_llm_owner'):
                model._current_llm_owner = None
                
            logger.error(f"向模型发送消息时出错: {str(e)}")
            retries += 1
            time.sleep(2)  # 遇到错误时稍长的延迟
    
    # 所有重试都失败时返回默认消息
    logger.error(f"在 {max_retries} 次尝试后无法获取模型响应")
    
    # 最后确保清除owner标记
    if owner and hasattr(model, '_current_llm_owner'):
        model._current_llm_owner = None
        
    return "无法获取模型响应，请稍后再试。"

def split_text_to_chunks(text: str, max_chunk_size: int = 8000) -> List[str]:
    """
    将长文本分割成更小的块，以适应LLM的上下文窗口
    
    参数:
        text: 要分割的文本
        max_chunk_size: 每个块的最大字符数
        
    返回:
        List[str]: 文本块列表
    """
    # 如果文本长度小于最大块大小，直接返回
    if len(text) <= max_chunk_size:
        return [text]
    
    # 按段落分割文本
    paragraphs = text.split("\n\n")
    chunks = []
    current_chunk = ""
    
    for paragraph in paragraphs:
        # 如果单个段落超过最大块大小，则进一步分割
        if len(paragraph) > max_chunk_size:
            # 按句子分割段落
            sentences = paragraph.split(". ")
            for sentence in sentences:
                if len(current_chunk) + len(sentence) + 2 <= max_chunk_size:
                    current_chunk += sentence + ". "
                else:
                    # 当前块已满，保存并开始新块
                    chunks.append(current_chunk.strip())
                    current_chunk = sentence + ". "
        else:
            # 检查添加整个段落是否会超出块大小
            if len(current_chunk) + len(paragraph) + 2 <= max_chunk_size:
                current_chunk += paragraph + "\n\n"
            else:
                # 当前块已满，保存并开始新块
                chunks.append(current_chunk.strip())
                current_chunk = paragraph + "\n\n"
    
    # 添加最后一个块（如果有内容）
    if current_chunk.strip():
        chunks.append(current_chunk.strip())
    
    return chunks

def get_completion_for_large_text(text: str, prompt_template: str, model: Any, max_chunk_size: int = 8000) -> str:
    """
    处理大文本，将其分块并获取每个块的完成，然后合并结果
    
    参数:
        text: 大型文本内容
        prompt_template: 包含{text}占位符的提示模板
        model: LLM模型实例
        max_chunk_size: 每个块的最大字符数
        
    返回:
        str: 合并后的响应
    """
    chunks = split_text_to_chunks(text, max_chunk_size)
    
    # 如果只有一个块，直接处理
    if len(chunks) == 1:
        prompt = prompt_template.format(text=chunks[0])
        return get_completion_with_prompt(prompt, model)
    
    # 处理多个块
    responses = []
    for i, chunk in enumerate(chunks):
        chunk_prompt = prompt_template.format(text=chunk)
        chunk_prompt += f"\n注意：这是文本的第 {i+1}/{len(chunks)} 部分。"
        
        response = get_completion_with_prompt(chunk_prompt, model)
        responses.append(response)
    
    # 合并响应
    combined_response = "\n\n".join(responses)
    
    # 如果合并后的响应很长，可能需要再次总结
    if len(combined_response) > max_chunk_size:
        summary_prompt = f"""
以下是对一个大型文本的分块分析结果。请总结这些分析，提供一个连贯的最终结果：

{combined_response}

总结：
"""
        return get_completion_with_prompt(summary_prompt, model)
    
    return combined_response 