"""
Configuration loader for Vera.
"""
import os
import yaml
from pathlib import Path
from typing import Any, Dict, Optional


class Config:
    """Load and access Vera configuration."""
    
    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            config_path = self._find_config()
        
        self._config = self._load(config_path)
    
    def _find_config(self) -> str:
        """Find config.yaml in standard locations."""
        locations = [
            Path(__file__).parent.parent.parent / "config.yaml",
            Path("/opt/vera/config.yaml"),
            Path.home() / ".vera" / "config.yaml",
        ]
        
        for loc in locations:
            if loc.exists():
                return str(loc)
        
        raise FileNotFoundError("config.yaml not found in standard locations")
    
    def _load(self, path: str) -> Dict[str, Any]:
        """Load YAML config and resolve environment variables."""
        with open(path, 'r') as f:
            config = yaml.safe_load(f)
        
        return self._resolve_env_vars(config.get('vera', {}))
    
    def _resolve_env_vars(self, obj: Any) -> Any:
        """Recursively resolve _env keys to environment variable values."""
        if isinstance(obj, dict):
            resolved = {}
            for key, value in obj.items():
                if key.endswith('_env') and isinstance(value, str):
                    # Convert key_env to key and get from environment
                    actual_key = key[:-4]  # Remove '_env' suffix
                    resolved[actual_key] = os.environ.get(value, '')
                else:
                    resolved[key] = self._resolve_env_vars(value)
            return resolved
        elif isinstance(obj, list):
            return [self._resolve_env_vars(item) for item in obj]
        return obj
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get a config value by dot-notation key."""
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    @property
    def qaqueue_api_url(self) -> str:
        return self.get('qaqueue.api_url', 'http://localhost:8008/api')
    
    @property
    def qaqueue_poll_interval(self) -> int:
        return self.get('qaqueue.poll_interval_seconds', 30)
    
    @property
    def display_type(self) -> str:
        return self.get('display.type', 'xvfb')
    
    @property
    def display_resolution(self) -> str:
        return self.get('display.resolution', '1920x1080')
    
    @property
    def execution_timeout(self) -> int:
        return self.get('execution.timeout_seconds', 300)
    
    @property
    def allowed_domains(self) -> list:
        return self.get('execution.allowed_domains', ['localhost'])
    
    @property
    def evaluator_model(self) -> str:
        return self.get('evaluator.model', 'gpt-4')
    
    @property
    def evidence_root(self) -> Path:
        return Path(self.get('evidence.root', './evidence'))
    
    @property
    def verdicts_root(self) -> Path:
        return Path(self.get('verdicts.root', './verdicts'))
    
    @property
    def logs_root(self) -> Path:
        return Path(self.get('logs.root', './logs'))
    
    @property
    def audit_enabled(self) -> bool:
        return self.get('safety.audit_logging', True)
    
    @property
    def rabbitmq_enabled(self) -> bool:
        return self.get('events.enabled', False)
    
    @property
    def rabbitmq_host(self) -> str:
        return self.get('events.host', 'localhost')
    
    @property
    def rabbitmq_exchange(self) -> str:
        return self.get('events.exchange', 'ccdf.events')
