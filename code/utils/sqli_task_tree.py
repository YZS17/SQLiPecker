#!/usr/bin/env python3
from rich.console import Console
from enum import Enum
import time
import copy
from typing import Dict, List, Optional, Union, Any, Tuple


class NodeStatus(Enum):
    """Enum representing the status of a task node"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    PRUNED = "pruned"
    SKIPPED = "skipped"


class NodeType(Enum):
    """Enum representing the type of a task node"""
    INFO_COLLECTION = "info_collection"
    INJECTION_POINT = "injection_point"
    INJECTION_METHOD = "injection_method"
    WAF_DETECTION = "waf_detection"
    WAF_BYPASS = "waf_bypass"
    DATABASE_INFO = "database_info"
    DATA_EXTRACTION = "data_extraction"


class TaskNode:
    """Class representing a node in the SQL Injection Task Tree"""
    
    def __init__(
        self,
        id: str,
        name: str,
        description: str,
        node_type: NodeType,
        status: NodeStatus = NodeStatus.PENDING,
        priority: int = 0,
        parent_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.id = id
        self.name = name
        self.description = description
        self.node_type = node_type
        self.status = status
        self.priority = priority
        self.parent_id = parent_id
        self.children: List[str] = []
        self.metadata = (metadata or {}).copy()
        if priority is not None:
            self.metadata.setdefault("priority_history", [priority])
        self.created_at = time.time()
        self.updated_at = time.time()
    
    def add_child(self, child_id: str) -> None:
        """Add a child node to this node"""
        if child_id not in self.children:
            self.children.append(child_id)
            self.updated_at = time.time()
    
    def remove_child(self, child_id: str) -> None:
        """Remove a child node from this node"""
        if child_id in self.children:
            self.children.remove(child_id)
            self.updated_at = time.time()
    
    def update_status(self, status: NodeStatus) -> None:
        """Update the status of this node"""
        self.status = status
        self.updated_at = time.time()

    def update_priority(self, priority: int) -> None:
        """Update the priority of the node and track its history"""
        if priority is None:
            return
        self.priority = priority
        history = self.metadata.setdefault("priority_history", [])
        history.append(priority)
        self.updated_at = time.time()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert this node to a dictionary"""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "node_type": self.node_type.value,
            "status": self.status.value,
            "priority": self.priority,
            "parent_id": self.parent_id,
            "children": self.children,
            "metadata": self.metadata,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TaskNode':
        """Create a TaskNode from a dictionary"""
        node = cls(
            id=data["id"],
            name=data["name"],
            description=data["description"],
            node_type=NodeType(data["node_type"]),
            status=NodeStatus(data["status"]),
            priority=data["priority"],
            parent_id=data["parent_id"],
            metadata=data["metadata"]
        )
        node.children = data["children"]
        node.created_at = data["created_at"]
        node.updated_at = data["updated_at"]
        return node


class SQLiTaskTree:
    """Class representing a SQL Injection Task Tree"""
    
    def __init__(self, name: str, description: str, use_task_tree: bool = True):
        self.name = name
        self.description = description
        self.nodes: Dict[str, TaskNode] = {}
        self.root_id: Optional[str] = None
        self.created_at = time.time()
        self.updated_at = time.time()
        # Initialize console for rendering
        self.console = Console()
        # Flag indicating whether tree rendering is enabled
        self.use_task_tree = use_task_tree
        self.last_render_time = 0.0
        self.render_cooldown = 1.0  # Cooldown between renders (seconds)
    
    def add_node(
        self,
        id: str,
        name: str,
        description: str,
        node_type: NodeType,
        status: NodeStatus = NodeStatus.PENDING,
        priority: int = 0,
        parent_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> TaskNode:
        """Add a node to the tree"""
        # Create the new node
        node = TaskNode(
            id=id,
            name=name,
            description=description,
            node_type=node_type,
            status=status,
            priority=priority,
            parent_id=parent_id,
            metadata=metadata
        )
        
        # Add the node to our nodes dictionary
        self.nodes[id] = node
        
        # If this is the first node, make it the root
        if self.root_id is None:
            self.root_id = id
        
        # If this node has a parent, add it as a child of the parent
        if parent_id is not None and parent_id in self.nodes:
            self.nodes[parent_id].add_child(id)
        
        self.updated_at = time.time()
        return node
    
    def get_node(self, id: str) -> Optional[TaskNode]:
        """Get a node by its ID"""
        return self.nodes.get(id)
    
    def update_node_status(self, id: str, status: NodeStatus) -> None:
        """Update the status of a node"""
        if id in self.nodes:
            self.nodes[id].update_status(status)
            self.updated_at = time.time()
    
    def prune_node(self, id: str) -> None:
        """Mark a node as pruned and optionally prune its children"""
        if id in self.nodes:
            self.nodes[id].update_status(NodeStatus.PRUNED)
            self.updated_at = time.time()
    
    def get_active_nodes(self) -> List[TaskNode]:
        """Get all active (non-pruned) nodes"""
        return [node for node in self.nodes.values() 
                if node.status != NodeStatus.PRUNED]
    
    def get_nodes_by_type(self, node_type: NodeType) -> List[TaskNode]:
        """Get all nodes of a specific type"""
        return [node for node in self.nodes.values() 
                if node.node_type == node_type]
    
    def get_nodes_by_status(self, status: NodeStatus) -> List[TaskNode]:
        """Get all nodes with a specific status"""
        return [node for node in self.nodes.values() 
                if node.status == status]
    
    def get_child_nodes(self, parent_id: str) -> List[TaskNode]:
        """Get all child nodes of a parent node"""
        if parent_id not in self.nodes:
            return []
        
        return [self.nodes[child_id] for child_id in self.nodes[parent_id].children 
                if child_id in self.nodes]
    
    def render_to_console(self) -> None:
        """Render the task tree as an ASCII diagram resembling the execution timeline."""
        if not self.use_task_tree:
            return

        current_time = time.time()
        if current_time - self.last_render_time < self.render_cooldown:
            return
        self.last_render_time = current_time

        if not self.root_id or self.root_id not in self.nodes:
            self.console.print("[bold red]No root node defined for the tree.[/]")
            return

        root_node = self.nodes[self.root_id]
        lines: List[str] = []

        header = f"{self.name}: {self.description}"
        lines.append("SQL Injection Task Tree")
        lines.append(f"└─{header}")
        # Render the root node beneath the header
        self._append_ascii_node(
            lines=lines,
            node_id=self.root_id,
            prefix="    ",
            is_last=True
        )

        output = "\n".join(lines)
        self.console.print(output)

    def _append_ascii_node(self, lines: List[str], node_id: str, prefix: str, is_last: bool) -> None:
        if node_id not in self.nodes:
            return

        node = self.nodes[node_id]
        connector = "└─" if is_last else "├─"
        lines.append(f"{prefix}{connector}{self._format_node_label(node)}")

        child_prefix = prefix + ("    " if is_last else "│   ")
        sorted_children = self._get_sorted_children(node)
        for idx, child in enumerate(sorted_children):
            self._append_ascii_node(
                lines=lines,
                node_id=child.id,
                prefix=child_prefix,
                is_last=idx == len(sorted_children) - 1
            )

    def _get_sorted_children(self, node: TaskNode) -> List[TaskNode]:
        return sorted(
            [self.nodes[child_id] for child_id in node.children if child_id in self.nodes],
            key=lambda x: (-x.priority, x.created_at)
        )

    def _format_node_label(self, node: TaskNode) -> str:
        status_icon = self._status_icon(node)

        # Prefer explicit parameter/type metadata when available
        display_name = node.name
        parameter = node.metadata.get("parameter")
        param_type = node.metadata.get("type")
        if parameter:
            display_name = f"{parameter}"
            if param_type:
                display_name += f" ({param_type.upper()})"

        base_label = f"{status_icon} {display_name}".strip()

        inline_details: List[str] = []
        priority_history = node.metadata.get("priority_history")
        if node.node_type == NodeType.INJECTION_POINT and priority_history:
            start_priority = priority_history[0]
            end_priority = priority_history[-1]
            if start_priority != end_priority and len(priority_history) > 1:
                inline_details.append(f"Priority: {start_priority} → {end_priority}")
            else:
                inline_details.append(f"Priority: {end_priority}")
        elif node.node_type == NodeType.INJECTION_POINT and node.priority:
            inline_details.append(f"Priority: {node.priority}")

        if node.metadata.get("success"):
            if inline_details:
                inline_details[-1] = inline_details[-1] + " ✅"
            else:
                inline_details.append("✅ Success")

        if node.status == NodeStatus.PRUNED and not any("Prun" in d for d in inline_details):
            inline_details.append("✂︎ Pruning")
        elif node.status == NodeStatus.SKIPPED:
            inline_details.append("Skipped")
        elif node.status == NodeStatus.IN_PROGRESS:
            inline_details.append("Running")
        elif node.status == NodeStatus.FAILED:
            inline_details.append("Failed")

        meta_bits: List[str] = []
        if node.metadata.get("injectable"):
            meta_bits.append("Injectable")
        if node.metadata.get("skipped"):
            meta_bits.append("Skipped")
        tamper = node.metadata.get("tamper")
        if tamper:
            meta_bits.append(f"Tamper: {tamper}")
        waf_strategy = node.metadata.get("waf_strategy")
        if waf_strategy:
            meta_bits.append(f"WAF: {waf_strategy}")
        command = node.metadata.get("command")
        if command:
            meta_bits.append(f"Cmd: {command}")
        notes = node.metadata.get("notes")
        if notes:
            meta_bits.append(notes)

        description = node.description or ""
        if description and description not in meta_bits and node.node_type != NodeType.INJECTION_POINT:
            meta_bits.append(description)

        label = base_label
        if inline_details:
            label = f"{base_label.ljust(34)} {' | '.join(inline_details)}"
        if meta_bits:
            label = f"{label}   ({' | '.join(meta_bits)})"
        return label

    @staticmethod
    def _status_icon(node: TaskNode) -> str:
        mapping = {
            NodeStatus.PENDING: "•",
            NodeStatus.IN_PROGRESS: "⏳",
            NodeStatus.COMPLETED: "✓",
            NodeStatus.FAILED: "✖",
            NodeStatus.PRUNED: "✂︎",
            NodeStatus.SKIPPED: "↷",
        }
        return mapping.get(node.status, "•")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert the tree to a dictionary"""
        return {
            "name": self.name,
            "description": self.description,
            "root_id": self.root_id,
            "nodes": {id: node.to_dict() for id, node in self.nodes.items()},
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SQLiTaskTree':
        """Create a SQLiTaskTree from a dictionary"""
        tree = cls(name=data["name"], description=data["description"])
        tree.root_id = data["root_id"]
        tree.created_at = data["created_at"]
        tree.updated_at = data["updated_at"]
        
        # Recreate all nodes
        for id, node_data in data["nodes"].items():
            node = TaskNode.from_dict(node_data)
            tree.nodes[id] = node
        
        return tree
    
    def clone(self) -> 'SQLiTaskTree':
        """Create a deep copy of this tree"""
        return SQLiTaskTree.from_dict(self.to_dict()) 
