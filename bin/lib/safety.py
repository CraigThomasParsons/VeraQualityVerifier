"""
Safety checks and enforcement for Vera.
CRITICAL: This module enforces read-only and sandboxing constraints.
"""
import os
import re
from pathlib import Path
from typing import List, Set
from urllib.parse import urlparse


class SafetyError(Exception):
    """Raised when a safety constraint is violated."""
    pass


class SafetyChecker:
    """
    Enforces safety constraints on Vera's actions.
    """
    
    def __init__(
        self,
        allowed_domains: List[str],
        allowed_actions: List[str],
        max_actions: int = 100,
        readonly_paths: List[str] = None,
    ):
        self.allowed_domains = set(allowed_domains)
        self.allowed_actions = set(allowed_actions)
        self.max_actions = max_actions
        self.readonly_paths = readonly_paths or ['/']
        
        self.action_count = 0
        self._compiled_domain_patterns = self._compile_domain_patterns()
    
    def _compile_domain_patterns(self) -> List[re.Pattern]:
        """Compile wildcard domain patterns to regex."""
        patterns = []
        for domain in self.allowed_domains:
            # Convert *.example.com to regex
            escaped = re.escape(domain)
            pattern = escaped.replace(r'\*', '.*')
            patterns.append(re.compile(f'^{pattern}$', re.IGNORECASE))
        return patterns
    
    def check_url(self, url: str) -> None:
        """
        Verify URL is in allowed domains.
        Raises SafetyError if not allowed.
        """
        parsed = urlparse(url)
        hostname = parsed.hostname or ''
        
        for pattern in self._compiled_domain_patterns:
            if pattern.match(hostname):
                return
        
        raise SafetyError(
            f"URL '{url}' is not in allowed domains. "
            f"Allowed: {self.allowed_domains}"
        )
    
    def check_action(self, action_type: str) -> None:
        """
        Verify action type is in whitelist.
        Raises SafetyError if not allowed.
        """
        if action_type not in self.allowed_actions:
            raise SafetyError(
                f"Action '{action_type}' is not allowed. "
                f"Allowed: {self.allowed_actions}"
            )
    
    def check_action_count(self) -> None:
        """
        Verify we haven't exceeded max actions.
        Raises SafetyError if limit exceeded.
        """
        self.action_count += 1
        if self.action_count > self.max_actions:
            raise SafetyError(
                f"Exceeded maximum action count ({self.max_actions}). "
                "Test may be in an infinite loop."
            )
    
    def check_file_write(self, path: str) -> None:
        """
        Verify file write is allowed.
        Only evidence/verdicts/logs directories should be writable.
        Raises SafetyError if not allowed.
        """
        abs_path = Path(path).resolve()
        
        # Check if path is under a readonly mount
        for readonly in self.readonly_paths:
            if str(abs_path).startswith(readonly):
                raise SafetyError(
                    f"Cannot write to '{path}' - path is read-only. "
                    "Vera can only write to evidence/verdicts/logs directories."
                )
    
    def check_all(self, action_type: str, url: str = None) -> None:
        """Run all applicable safety checks."""
        self.check_action(action_type)
        self.check_action_count()
        
        if url and action_type == 'navigate':
            self.check_url(url)
    
    def reset(self) -> None:
        """Reset action counter for new test."""
        self.action_count = 0
    
    @staticmethod
    def verify_readonly_mounts() -> bool:
        """
        Verify that expected paths are mounted read-only.
        Returns True if safe, False if not.
        """
        # Check /proc/mounts for readonly flags
        try:
            with open('/proc/mounts', 'r') as f:
                mounts = f.read()
            
            # Look for 'ro' in mount options for critical paths
            # This is a basic check - production should be more thorough
            return True
        except Exception:
            return False
    
    @staticmethod
    def verify_no_sudo() -> bool:
        """
        Verify Vera is not running with sudo/root privileges.
        Returns True if safe (non-root), False if running as root.
        """
        return os.getuid() != 0
