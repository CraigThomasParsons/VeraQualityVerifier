"""
RabbitMQ event bus integration for Vera.
Publishes verdicts to ccdf.events exchange.
"""
import json
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

import pika


class EventBus:
    """
    Publishes events to RabbitMQ ccdf.events exchange.
    """
    
    def __init__(
        self,
        host: str = "localhost",
        port: int = 5672,
        username: str = "guest",
        password: str = "guest",
        exchange: str = "ccdf.events",
    ):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.exchange = exchange
        
        self._connection: Optional[pika.BlockingConnection] = None
        self._channel: Optional[pika.channel.Channel] = None
    
    def connect(self) -> None:
        """Establish connection to RabbitMQ."""
        credentials = pika.PlainCredentials(self.username, self.password)
        parameters = pika.ConnectionParameters(
            host=self.host,
            port=self.port,
            credentials=credentials,
        )
        
        self._connection = pika.BlockingConnection(parameters)
        self._channel = self._connection.channel()
        
        # Declare the exchange (idempotent)
        self._channel.exchange_declare(
            exchange=self.exchange,
            exchange_type='topic',
            durable=True,
        )
    
    def disconnect(self) -> None:
        """Close connection to RabbitMQ."""
        if self._channel:
            self._channel.close()
            self._channel = None
        if self._connection:
            self._connection.close()
            self._connection = None
    
    def publish(
        self,
        routing_key: str,
        payload: Dict[str, Any],
        correlation_id: Optional[str] = None,
    ) -> str:
        """
        Publish an event to the exchange.
        Returns the event_id.
        """
        if not self._channel:
            raise RuntimeError("Not connected to RabbitMQ")
        
        event_id = str(uuid.uuid4())
        
        message = {
            "event_id": event_id,
            "event_type": routing_key,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "source": "vera",
            "correlation_id": correlation_id,
            "payload": payload,
        }
        
        self._channel.basic_publish(
            exchange=self.exchange,
            routing_key=routing_key,
            body=json.dumps(message),
            properties=pika.BasicProperties(
                content_type='application/json',
                delivery_mode=2,  # Persistent
                message_id=event_id,
                correlation_id=correlation_id,
            ),
        )
        
        return event_id
    
    def publish_pass(
        self,
        task_id: str,
        verdict_data: Dict[str, Any],
        correlation_id: Optional[str] = None,
    ) -> str:
        """Publish a PASS verdict to piper.task.confirmed."""
        return self.publish(
            routing_key="piper.task.confirmed",
            payload={
                "task_id": task_id,
                "verdict": "PASS",
                **verdict_data,
            },
            correlation_id=correlation_id,
        )
    
    def publish_fail(
        self,
        task_id: str,
        verdict_data: Dict[str, Any],
        correlation_id: Optional[str] = None,
    ) -> str:
        """Publish a FAIL verdict to devbacklog.task.failed."""
        return self.publish(
            routing_key="devbacklog.task.failed",
            payload={
                "task_id": task_id,
                "verdict": "FAIL",
                **verdict_data,
            },
            correlation_id=correlation_id,
        )
    
    def __enter__(self):
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()
        return False
