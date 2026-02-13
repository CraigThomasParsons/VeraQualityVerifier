"""
Task consumer for Vera.
Pulls tasks from QAQueue API for evaluation.
"""
import json
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import httpx


@dataclass
class TestStep:
    """A single test step to execute."""
    action: str
    selector: Optional[str] = None
    value: Optional[str] = None
    url: Optional[str] = None
    timeout: int = 5000
    name: Optional[str] = None


@dataclass
class Story:
    """Story information from WritersRoom."""
    title: str
    description: str
    acceptance_criteria: List[str]


@dataclass
class Task:
    """A QA task to evaluate."""
    task_id: str
    correlation_id: str
    story: Story
    test_instructions: List[TestStep]
    expected_outcome: Dict[str, Any]
    target_url: str
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Task':
        """Create Task from API response."""
        story = Story(
            title=data['story']['title'],
            description=data['story'].get('description', ''),
            acceptance_criteria=data['story'].get('acceptance_criteria', []),
        )
        
        steps = []
        for step_data in data.get('test_instructions', {}).get('steps', []):
            steps.append(TestStep(
                action=step_data['action'],
                selector=step_data.get('selector'),
                value=step_data.get('value'),
                url=step_data.get('url'),
                timeout=step_data.get('timeout', 5000),
                name=step_data.get('name'),
            ))
        
        return cls(
            task_id=data['task_id'],
            correlation_id=data.get('correlation_id', ''),
            story=story,
            test_instructions=steps,
            expected_outcome=data.get('expected_outcome', {}),
            target_url=data.get('test_instructions', {}).get('target_url', ''),
        )


class TaskConsumer:
    """
    Consumes tasks from QAQueue API.
    """
    
    def __init__(
        self,
        api_url: str,
        api_token: Optional[str] = None,
        poll_interval: int = 30,
    ):
        self.api_url = api_url.rstrip('/')
        self.api_token = api_token
        self.poll_interval = poll_interval
        
        self._client = httpx.Client(
            timeout=30.0,
            headers=self._get_headers(),
        )
    
    def _get_headers(self) -> Dict[str, str]:
        """Get HTTP headers including auth token."""
        headers = {
            'Accept': 'application/json',
            'Content-Type': 'application/json',
        }
        if self.api_token:
            headers['Authorization'] = f'Bearer {self.api_token}'
        return headers
    
    def fetch_next_task(self) -> Optional[Task]:
        """
        Fetch the next task ready for QA evaluation.
        Returns None if no tasks available.
        """
        try:
            response = self._client.get(
                f"{self.api_url}/tasks/next-for-qa"
            )
            
            if response.status_code == 204:
                # No tasks available
                return None
            
            response.raise_for_status()
            data = response.json()
            
            return Task.from_dict(data)
        
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise
    
    def claim_task(self, task_id: str) -> bool:
        """
        Claim a task for processing.
        Returns True if successfully claimed.
        """
        try:
            response = self._client.post(
                f"{self.api_url}/tasks/{task_id}/claim",
                json={"agent": "vera"}
            )
            return response.status_code == 200
        except Exception:
            return False
    
    def submit_verdict(
        self,
        task_id: str,
        verdict: str,
        confidence: float,
        reasoning: str,
        evidence_paths: List[str],
    ) -> bool:
        """
        Submit verdict back to QAQueue.
        Returns True if successfully submitted.
        """
        try:
            response = self._client.post(
                f"{self.api_url}/tasks/{task_id}/verdict",
                json={
                    "verdict": verdict,
                    "confidence": confidence,
                    "reasoning": reasoning,
                    "evidence_paths": evidence_paths,
                    "agent": "vera",
                }
            )
            return response.status_code == 200
        except Exception:
            return False
    
    def poll_forever(self, callback):
        """
        Poll for tasks forever, calling callback for each task.
        """
        while True:
            task = self.fetch_next_task()
            
            if task:
                if self.claim_task(task.task_id):
                    callback(task)
            
            time.sleep(self.poll_interval)
    
    def close(self) -> None:
        """Close the HTTP client."""
        self._client.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False
