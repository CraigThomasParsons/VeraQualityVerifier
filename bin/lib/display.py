"""
Virtual display management for Vera.
Handles Xvfb, VNC, or native display setup.
"""
import os
import subprocess
from typing import Optional

from pyvirtualdisplay import Display


class DisplayManager:
    """
    Manages virtual display for headless browser automation.
    """
    
    def __init__(
        self,
        display_type: str = "xvfb",
        resolution: str = "1920x1080",
        display_number: int = 99,
    ):
        self.display_type = display_type
        self.resolution = resolution
        self.display_number = display_number
        self._display: Optional[Display] = None
        
        width, height = resolution.split('x')
        self.width = int(width)
        self.height = int(height)
    
    def start(self) -> None:
        """Start the virtual display."""
        if self.display_type == "native":
            # Use existing DISPLAY environment variable
            if not os.environ.get('DISPLAY'):
                raise RuntimeError("No DISPLAY environment variable set")
            return
        
        if self.display_type == "xvfb":
            self._display = Display(
                visible=False,
                size=(self.width, self.height),
                backend="xvfb",
            )
            self._display.start()
            os.environ['DISPLAY'] = f":{self._display.display}"
        
        elif self.display_type == "vnc":
            # For VNC, assume external VNC server is running
            os.environ['DISPLAY'] = f":{self.display_number}"
        
        else:
            raise ValueError(f"Unknown display type: {self.display_type}")
    
    def stop(self) -> None:
        """Stop the virtual display."""
        if self._display:
            self._display.stop()
            self._display = None
    
    def get_display(self) -> str:
        """Get the current DISPLAY value."""
        return os.environ.get('DISPLAY', ':0')
    
    def take_screenshot(self, output_path: str) -> bool:
        """
        Take a screenshot of the current display.
        Returns True on success, False on failure.
        """
        try:
            # Use scrot or import for X11 screenshot
            result = subprocess.run(
                ['import', '-window', 'root', output_path],
                capture_output=True,
                timeout=10,
            )
            return result.returncode == 0
        except Exception:
            return False
    
    def __enter__(self):
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
        return False
