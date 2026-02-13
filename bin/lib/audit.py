"""
Audit logging for Vera.
Every action must be logged for security and debugging.
"""
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

import structlog


class AuditLogger:
    """
    Logs every action Vera takes for security audit trail.
    """
    
    def __init__(self, task_id: str, logs_root: Path):
        self.task_id = task_id
        self.logs_root = logs_root
        self.logs_root.mkdir(parents=True, exist_ok=True)
        
        self.log_file = self.logs_root / f"{task_id}_actions.log"
        self.actions: list = []
        self.start_time = datetime.utcnow()
        
        # Set up structured logger
        self.logger = structlog.get_logger().bind(task_id=task_id)
        
        # File handler for this task
        self._file_handler = logging.FileHandler(self.log_file)
        self._file_handler.setFormatter(
            logging.Formatter('%(asctime)s | %(message)s')
        )
    
    def log_action(
        self,
        action_type: str,
        details: Dict[str, Any],
        success: bool = True,
        error: Optional[str] = None
    ) -> None:
        """Log a single action."""
        timestamp = datetime.utcnow().isoformat()
        
        entry = {
            "timestamp": timestamp,
            "action_type": action_type,
            "details": details,
            "success": success,
            "error": error,
        }
        
        self.actions.append(entry)
        
        # Write to file immediately
        with open(self.log_file, 'a') as f:
            f.write(json.dumps(entry) + "\n")
        
        # Also log to structured logger
        if success:
            self.logger.info(action_type, **details)
        else:
            self.logger.error(action_type, error=error, **details)
    
    def log_navigate(self, url: str, success: bool = True, error: Optional[str] = None):
        self.log_action("navigate", {"url": url}, success, error)
    
    def log_click(self, selector: str, x: int = 0, y: int = 0, success: bool = True, error: Optional[str] = None):
        self.log_action("click", {"selector": selector, "x": x, "y": y}, success, error)
    
    def log_type(self, selector: str, value_length: int, success: bool = True, error: Optional[str] = None):
        # Never log actual typed values for security
        self.log_action("type", {"selector": selector, "value_length": value_length}, success, error)
    
    def log_screenshot(self, path: str, success: bool = True, error: Optional[str] = None):
        self.log_action("screenshot", {"path": path}, success, error)
    
    def log_wait(self, selector: str, timeout: int, success: bool = True, error: Optional[str] = None):
        self.log_action("wait", {"selector": selector, "timeout": timeout}, success, error)
    
    def log_ai_request(self, model: str, prompt_length: int, success: bool = True, error: Optional[str] = None):
        self.log_action("ai_request", {"model": model, "prompt_length": prompt_length}, success, error)
    
    def log_ai_response(self, verdict: str, confidence: float, success: bool = True, error: Optional[str] = None):
        self.log_action("ai_response", {"verdict": verdict, "confidence": confidence}, success, error)
    
    def log_event_publish(self, routing_key: str, success: bool = True, error: Optional[str] = None):
        self.log_action("event_publish", {"routing_key": routing_key}, success, error)
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary of all actions for this task."""
        end_time = datetime.utcnow()
        duration = (end_time - self.start_time).total_seconds()
        
        return {
            "task_id": self.task_id,
            "start_time": self.start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "duration_seconds": duration,
            "total_actions": len(self.actions),
            "successful_actions": sum(1 for a in self.actions if a["success"]),
            "failed_actions": sum(1 for a in self.actions if not a["success"]),
            "action_types": list(set(a["action_type"] for a in self.actions)),
        }
    
    def close(self) -> None:
        """Write final summary and close."""
        summary = self.get_summary()
        summary_file = self.logs_root / f"{self.task_id}_summary.json"
        
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
        
        self.logger.info("audit_complete", **summary)
