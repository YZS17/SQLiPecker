import asyncio
import json
import uuid
from typing import Dict, List, Any, Optional

from fastapi import WebSocket, WebSocketDisconnect


class TerminalWebSocketManager:
    """
    管理终端WebSocket连接的类
    处理实时终端输出和用户交互
    """
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.session_data: Dict[str, Dict[str, Any]] = {}
        self.selection_events: Dict[str, asyncio.Event] = {}
        self.selection_results: Dict[str, str] = {}
    
    async def connect(self, websocket: WebSocket, session_id: str) -> None:
        """
        建立WebSocket连接
        """
        await websocket.accept()
        self.active_connections[session_id] = websocket
        self.session_data[session_id] = {
            "output_buffer": [],
            "current_prompt": None,
            "options": [],
            "selected_index": 0
        }
        self.selection_events[session_id] = asyncio.Event()
        
        # 发送连接成功消息
        await self.send_message(session_id, {
            "type": "connection",
            "status": "connected",
            "session_id": session_id
        })
    
    def disconnect(self, session_id: str) -> None:
        """
        断开WebSocket连接
        """
        if session_id in self.active_connections:
            del self.active_connections[session_id]
        if session_id in self.session_data:
            del self.session_data[session_id]
        if session_id in self.selection_events:
            self.selection_events[session_id].set()  # 设置事件以避免阻塞
            del self.selection_events[session_id]
        if session_id in self.selection_results:
            del self.selection_results[session_id]
    
    async def send_message(self, session_id: str, message: Dict[str, Any]) -> None:
        """
        向指定会话发送消息
        """
        if session_id in self.active_connections:
            await self.active_connections[session_id].send_json(message)
    
    async def broadcast(self, message: Dict[str, Any]) -> None:
        """
        向所有活跃连接广播消息
        """
        for session_id in self.active_connections:
            await self.send_message(session_id, message)
    
    async def send_terminal_output(self, session_id: str, content: str) -> None:
        """
        发送终端输出内容
        """
        await self.send_message(session_id, {
            "type": "output",
            "content": content
        })
    
    async def send_progress_update(self, session_id: str, percent: int, message: str) -> None:
        """
        发送进度更新
        """
        await self.send_message(session_id, {
            "type": "progress",
            "percent": percent,
            "message": message
        })
    
    async def send_prompt(self, session_id: str, title: str, options: List[str]) -> str:
        """
        发送选择提示并等待用户选择
        返回用户的选择结果
        """
        # 保存当前提示信息
        self.session_data[session_id]["current_prompt"] = title
        self.session_data[session_id]["options"] = options
        self.session_data[session_id]["selected_index"] = 0
        
        # 重置选择事件
        self.selection_events[session_id] = asyncio.Event()
        
        # 发送提示消息
        await self.send_message(session_id, {
            "type": "prompt",
            "title": title,
            "options": options
        })
        
        # 等待用户选择
        await self.selection_events[session_id].wait()
        
        # 返回选择结果
        result = self.selection_results.get(session_id, "")
        return result
    
    def handle_selection(self, session_id: str, selection: str) -> None:
        """
        处理用户选择
        """
        if session_id not in self.session_data:
            return
        
        session = self.session_data[session_id]
        
        if selection == "up" and session["selected_index"] > 0:
            # 向上移动选择
            session["selected_index"] -= 1
        elif selection == "down" and session["selected_index"] < len(session["options"]) - 1:
            # 向下移动选择
            session["selected_index"] += 1
        elif selection in ["confirm", "enter"]:
            # 确认选择
            if "options" in session and session["options"]:
                selected_option = session["options"][session["selected_index"]]
                self.selection_results[session_id] = selected_option
                self.selection_events[session_id].set()
    
    async def handle_command(self, session_id: str, command: str) -> None:
        """
        处理用户命令
        """
        if command.startswith("selection:"):
            selection_type = command.split(":", 1)[1]
            self.handle_selection(session_id, selection_type)
        else:
            # 处理用户输入的命令
            try:
                # 这里可以根据需要实现不同的命令处理逻辑
                # 例如：执行系统命令、调用内部函数等
                
                # 简单的命令处理示例
                if command.lower() == "help":
                    await self.send_terminal_output(session_id, """
<span style="color:cyan">可用命令:</span>
- help: 显示帮助信息
- clear: 清空终端
- status: 显示当前状态
- exit: 退出当前会话
                    """)
                elif command.lower() == "clear":
                    # 清空命令不需要实际操作，前端会处理
                    await self.send_terminal_output(session_id, '<span style="color:green">终端已清空</span>\n')
                elif command.lower() == "status":
                    await self.send_terminal_output(session_id, '<span style="color:green">系统状态: 正常运行中</span>\n')
                elif command.lower() == "exit":
                    await self.send_terminal_output(session_id, '<span style="color:yellow">退出会话...</span>\n')
                    # 可以在这里添加退出逻辑
                else:
                    # 对于未识别的命令，可以返回提示信息
                    await self.send_terminal_output(session_id, f'<span style="color:yellow">未识别的命令: {command}</span>\n')
                    await self.send_terminal_output(session_id, "输入 'help' 获取可用命令列表\n")
            except Exception as e:
                # 处理命令执行过程中的异常
                await self.send_terminal_output(session_id, f'<span style="color:red">命令执行错误: {str(e)}</span>\n')


# 创建全局WebSocket管理器实例
terminal_manager = TerminalWebSocketManager()


def get_terminal_manager() -> TerminalWebSocketManager:
    """
    获取终端WebSocket管理器实例
    """
    return terminal_manager


def generate_session_id() -> str:
    """
    生成唯一的会话ID
    """
    return str(uuid.uuid4())