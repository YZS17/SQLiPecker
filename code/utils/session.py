import streamlit as st
import json
import os
import hashlib
import time
from datetime import datetime, timedelta

class SessionManager:
    """用户会话管理类，处理用户认证和会话状态"""
    
    # 用户数据文件路径
    USER_DATA_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'users.json')
    
    @classmethod
    def init_session(cls):
        """初始化会话状态"""
        if 'user_logged_in' not in st.session_state:
            st.session_state.user_logged_in = False
        if 'username' not in st.session_state:
            st.session_state.username = None
        if 'login_time' not in st.session_state:
            st.session_state.login_time = None
        
        # 确保用户数据目录存在
        os.makedirs(os.path.dirname(cls.USER_DATA_FILE), exist_ok=True)
        
        # 确保用户数据文件存在
        if not os.path.exists(cls.USER_DATA_FILE):
            with open(cls.USER_DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump({}, f)
    
    @classmethod
    def hash_password(cls, password):
        """对密码进行哈希处理"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    @classmethod
    def register_user(cls, username, password):
        """注册新用户"""
        # 读取现有用户数据
        try:
            with open(cls.USER_DATA_FILE, 'r', encoding='utf-8') as f:
                users = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            users = {}
        
        # 检查用户名是否已存在
        if username in users:
            return False, "用户名已存在"
        
        # 添加新用户
        users[username] = {
            "password": cls.hash_password(password),
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "last_login": None
        }
        
        # 保存用户数据
        with open(cls.USER_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(users, f, ensure_ascii=False, indent=4)
        
        return True, "注册成功"
    
    @classmethod
    def login(cls, username, password):
        """用户登录"""
        # 读取用户数据
        try:
            with open(cls.USER_DATA_FILE, 'r', encoding='utf-8') as f:
                users = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return False, "用户数据错误"
        
        # 检查用户名是否存在
        if username not in users:
            return False, "用户名或密码错误"
        
        # 验证密码
        if users[username]["password"] != cls.hash_password(password):
            return False, "用户名或密码错误"
        
        # 更新登录时间
        users[username]["last_login"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(cls.USER_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(users, f, ensure_ascii=False, indent=4)
        
        # 设置会话状态
        st.session_state.user_logged_in = True
        st.session_state.username = username
        st.session_state.login_time = time.time()
        
        return True, "登录成功"
    
    @classmethod
    def logout(cls):
        """用户登出"""
        st.session_state.user_logged_in = False
        st.session_state.username = None
        st.session_state.login_time = None
    
    @classmethod
    def is_logged_in(cls):
        """检查用户是否已登录"""
        # 检查登录状态
        if not st.session_state.get('user_logged_in', False):
            return False
        
        # 检查会话是否过期（2小时后过期）
        login_time = st.session_state.get('login_time')
        if login_time and (time.time() - login_time) > 7200:  # 2小时 = 7200秒
            cls.logout()
            return False
        
        return True
    
    @classmethod
    def get_username(cls):
        """获取当前登录用户名"""
        return st.session_state.get('username')
    
    @classmethod
    def get_user_info(cls, username=None):
        """获取用户信息"""
        if username is None:
            username = cls.get_username()
            if not username:
                return None
        
        try:
            with open(cls.USER_DATA_FILE, 'r', encoding='utf-8') as f:
                users = json.load(f)
                if username in users:
                    user_info = users[username].copy()
                    # 移除敏感信息
                    if 'password' in user_info:
                        del user_info['password']
                    return user_info
        except (json.JSONDecodeError, FileNotFoundError):
            pass
        
        return None