"""
Test executor for Vera.
Performs keyboard/mouse automation via pyautogui.
"""
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pyautogui
from PIL import Image

from lib.audit import AuditLogger
from lib.safety import SafetyChecker, SafetyError


# Safety settings for pyautogui
pyautogui.FAILSAFE = True  # Move mouse to corner to abort
pyautogui.PAUSE = 0.5  # Pause between actions


class TestExecutor:
    """
    Executes test steps via keyboard/mouse automation.
    """
    
    def __init__(
        self,
        safety: SafetyChecker,
        audit: AuditLogger,
        evidence_dir: Path,
        timeout: int = 300,
    ):
        self.safety = safety
        self.audit = audit
        self.evidence_dir = evidence_dir
        self.timeout = timeout
        
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
        self.screenshots: List[Dict[str, Any]] = []
        self.step_count = 0
    
    def execute_steps(self, steps: List[Any], target_url: str) -> Dict[str, Any]:
        """
        Execute all test steps.
        Returns result dict with success status and evidence.
        """
        start_time = time.time()
        errors = []
        
        # Start by navigating to target URL
        if target_url:
            self._navigate(target_url)
        
        for step in steps:
            # Check timeout
            if time.time() - start_time > self.timeout:
                errors.append("Test timeout exceeded")
                break
            
            try:
                self._execute_step(step)
            except SafetyError as e:
                errors.append(f"Safety violation: {e}")
                break
            except Exception as e:
                errors.append(f"Step failed: {e}")
                # Take error screenshot
                self._screenshot(f"error_{self.step_count}")
        
        # Final screenshot
        self._screenshot("final_state")
        
        return {
            "success": len(errors) == 0,
            "errors": errors,
            "screenshots": self.screenshots,
            "step_count": self.step_count,
            "duration_seconds": time.time() - start_time,
        }
    
    def _execute_step(self, step) -> None:
        """Execute a single test step."""
        self.step_count += 1
        action = step.action
        
        # Safety check
        url = getattr(step, 'url', None)
        self.safety.check_all(action, url)
        
        if action == "navigate":
            self._navigate(step.url)
        elif action == "click":
            self._click(step.selector)
        elif action == "type":
            self._type(step.selector, step.value)
        elif action == "wait":
            self._wait(step.selector, step.timeout)
        elif action == "screenshot":
            self._screenshot(step.name or f"step_{self.step_count}")
        elif action == "scroll":
            self._scroll(step.value)
        elif action == "hover":
            self._hover(step.selector)
        else:
            raise ValueError(f"Unknown action: {action}")
    
    def _navigate(self, url: str) -> None:
        """Navigate browser to URL."""
        self.safety.check_url(url)
        
        # This assumes a browser is open
        # In practice, you'd use selenium or playwright
        # For now, simulate with keyboard shortcut
        pyautogui.hotkey('ctrl', 'l')  # Focus address bar
        time.sleep(0.2)
        pyautogui.typewrite(url, interval=0.02)
        pyautogui.press('enter')
        time.sleep(2)  # Wait for page load
        
        self.audit.log_navigate(url)
    
    def _click(self, selector: str) -> None:
        """Click on element by selector."""
        # In practice, you'd locate element via browser automation
        # For now, this is a placeholder
        x, y = self._locate_element(selector)
        pyautogui.click(x, y)
        
        self.audit.log_click(selector, x, y)
    
    def _type(self, selector: str, value: str) -> None:
        """Type text into element."""
        x, y = self._locate_element(selector)
        pyautogui.click(x, y)
        time.sleep(0.1)
        pyautogui.typewrite(value, interval=0.02)
        
        self.audit.log_type(selector, len(value))
    
    def _wait(self, selector: str, timeout: int) -> None:
        """Wait for element to appear."""
        # In practice, poll for element visibility
        timeout_seconds = timeout / 1000
        time.sleep(min(timeout_seconds, 5))
        
        self.audit.log_wait(selector, timeout)
    
    def _screenshot(self, name: str) -> None:
        """Capture screenshot."""
        filename = f"{name}.png"
        filepath = self.evidence_dir / filename
        
        screenshot = pyautogui.screenshot()
        screenshot.save(str(filepath))
        
        self.screenshots.append({
            "step": self.step_count,
            "name": name,
            "path": str(filepath),
        })
        
        self.audit.log_screenshot(str(filepath))
    
    def _scroll(self, amount: str) -> None:
        """Scroll the page."""
        try:
            pixels = int(amount)
            clicks = pixels // 100
            pyautogui.scroll(clicks)
        except ValueError:
            pass
    
    def _hover(self, selector: str) -> None:
        """Hover over element."""
        x, y = self._locate_element(selector)
        pyautogui.moveTo(x, y)
    
    def _locate_element(self, selector: str) -> Tuple[int, int]:
        """
        Locate element on screen by selector.
        Returns (x, y) coordinates.
        
        In practice, this would use browser DevTools or image recognition.
        For now, returns center of screen as placeholder.
        """
        # Placeholder - in real implementation:
        # 1. Use selenium/playwright to get element bounds
        # 2. Or use image recognition to find element
        screen_width, screen_height = pyautogui.size()
        return screen_width // 2, screen_height // 2
