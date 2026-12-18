#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
模型管理器 - 负责模型实例的缓存和复用

避免多个智能体重复初始化相同的模型，提高启动速度和资源利用率
"""

from typing import Dict, Optional
from utils.APIs.module_import import dynamic_import


class ModelManager:
    """
    模型管理器单例类
    
    缓存已初始化的模型实例，避免重复创建
    """
    _instance = None
    _models: Dict[str, object] = {}
    _init_count: Dict[str, int] = {}
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ModelManager, cls).__new__(cls)
        return cls._instance
    
    def get_or_create_model(self, 
                           model_name: str, 
                           log_dir: str, 
                           use_langfuse_logging: bool = False,
                           force_new: bool = False) -> object:
        """
        获取或创建模型实例
        
        参数:
            model_name: 模型名称
            log_dir: 日志目录
            use_langfuse_logging: 是否使用langfuse日志
            force_new: 是否强制创建新实例（默认False，使用缓存）
        
        返回:
            模型实例
        """
        # 创建缓存键（包含所有影响模型行为的参数）
        cache_key = f"{model_name}|{log_dir}|{use_langfuse_logging}"
        
        # 如果不强制创建新实例且缓存中存在，则返回缓存的实例
        if not force_new and cache_key in self._models:
            # 更新使用计数
            self._init_count[cache_key] = self._init_count.get(cache_key, 0) + 1
            # 不再打印复用信息，避免日志冗余
            return self._models[cache_key]
        
        # 创建新实例（静默初始化，不打印日志）
        # 日志由 dynamic_import 内部控制（仅对新模型打印）
        model_instance = dynamic_import(model_name, log_dir, use_langfuse_logging)
        
        # 存入缓存
        self._models[cache_key] = model_instance
        self._init_count[cache_key] = 1
        
        return model_instance
    
    def get_model_info(self) -> Dict[str, int]:
        """
        获取模型缓存信息
        
        返回:
            包含模型名称和复用次数的字典
        """
        return dict(self._init_count)
    
    def clear_cache(self):
        """清空模型缓存"""
        self._models.clear()
        self._init_count.clear()
        print("[模型管理] 已清空模型缓存")
    
    def get_cache_size(self) -> int:
        """获取当前缓存的模型数量"""
        return len(self._models)
    
    def print_summary(self):
        """打印模型使用摘要"""
        if not self._init_count:
            print("[模型管理] 没有模型被初始化")
            return
        
        print("\n" + "="*60)
        print("模型使用摘要:")
        print("="*60)
        
        total_reuses = 0
        for cache_key, count in self._init_count.items():
            parts = cache_key.split('|')
            model_name = parts[0]
            reuse_count = count - 1  # 减去第一次初始化
            total_reuses += reuse_count
            
            if count > 1:
                print(f"  [OK] {model_name}: 初始化1次, 复用{reuse_count}次")
            else:
                print(f"  [OK] {model_name}: 初始化1次")
        
        print("-"*60)
        print(f"总计: {len(self._models)} 个独立模型实例")
        if total_reuses > 0:
            print(f"通过复用避免了 {total_reuses} 次重复初始化")
        print("="*60 + "\n")


# 全局单例实例
_model_manager = ModelManager()


def get_model(model_name: str, 
              log_dir: str, 
              use_langfuse_logging: bool = False,
              force_new: bool = True) -> object:  # 临时改为 True，避免 token 重复计数
    """
    便捷函数：获取或创建模型实例
    
    注意：当前默认 force_new=True（每次创建新实例）以避免 token 重复计数问题。
    等 token tracking 机制完善后会改回 False 以启用缓存。
    
    参数:
        model_name: 模型名称
        log_dir: 日志目录
        use_langfuse_logging: 是否使用langfuse日志
        force_new: 是否强制创建新实例（当前默认True）
    
    返回:
        模型实例
    
    示例:
        # 在不同智能体中使用相同模型（当前会创建独立实例）
        model1 = get_model('gpt-4o', 'logs')  # 创建实例1
        model2 = get_model('gpt-4o', 'logs')  # 创建实例2（避免token重复）
        
        # 使用不同模型
        reasoning_model = get_model('gpt-4o', 'logs')
        general_model = get_model('gpt-3.5-turbo', 'logs')
    """
    return _model_manager.get_or_create_model(
        model_name, log_dir, use_langfuse_logging, force_new
    )


def get_model_manager() -> ModelManager:
    """获取模型管理器单例"""
    return _model_manager


def print_model_summary():
    """打印模型使用摘要"""
    _model_manager.print_summary()


# 向后兼容：保留原有的 dynamic_import 接口
# 但默认启用缓存
def cached_dynamic_import(model_name: str, 
                         log_dir: str, 
                         use_langfuse_logging: bool = False,
                         use_cache: bool = True) -> object:
    """
    带缓存的动态模型导入
    
    这个函数可以直接替换原来的 dynamic_import，
    默认启用缓存以避免重复初始化
    
    参数:
        model_name: 模型名称
        log_dir: 日志目录
        use_langfuse_logging: 是否使用langfuse日志
        use_cache: 是否使用缓存（默认True）
    
    返回:
        模型实例
    """
    if use_cache:
        return get_model(model_name, log_dir, use_langfuse_logging)
    else:
        # 不使用缓存，直接创建新实例
        from utils.APIs.module_import import dynamic_import
        return dynamic_import(model_name, log_dir, use_langfuse_logging)

