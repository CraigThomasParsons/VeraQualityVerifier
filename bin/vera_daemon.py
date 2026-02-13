#!/usr/bin/env python3
"""
Vera Daemon - Visual QA Agent
Main entry point for the Vera service.
"""
import os
import sys
import signal
import logging
from pathlib import Path

import click
import structlog

# Add lib to path
sys.path.insert(0, str(Path(__file__).parent))

from lib.config import Config
from lib.audit import AuditLogger
from lib.safety import SafetyChecker
from lib.display import DisplayManager
from lib.event_bus import EventBus
from task_consumer import TaskConsumer, Task
from test_executor import TestExecutor
from evidence_capture import EvidenceCapture
from ai_evaluator import AIEvaluator


# Configure logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


class VeraDaemon:
    """Main Vera daemon process."""
    
    def __init__(self, config: Config, verbose: bool = False):
        self.config = config
        self.verbose = verbose
        self.running = True
        
        # Set log level
        log_level = logging.DEBUG if verbose else logging.INFO
        logging.basicConfig(level=log_level)
        
        # Initialize components
        self.display = DisplayManager(
            display_type=config.display_type,
            resolution=config.display_resolution,
        )
        
        self.consumer = TaskConsumer(
            api_url=config.qaqueue_api_url,
            poll_interval=config.qaqueue_poll_interval,
        )
        
        self.evidence_capture = EvidenceCapture(
            evidence_dir=config.evidence_root,
        )
        
        # Event bus (optional)
        self.event_bus = None
        if config.rabbitmq_enabled:
            self.event_bus = EventBus(
                host=config.rabbitmq_host,
                exchange=config.rabbitmq_exchange,
            )
    
    def process_task(self, task: Task) -> None:
        """Process a single QA task."""
        logger.info("processing_task", task_id=task.task_id)
        
        # Create task-specific directories
        task_evidence_dir = self.config.evidence_root / task.task_id
        task_evidence_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize audit logger
        audit = AuditLogger(
            task_id=task.task_id,
            logs_root=self.config.logs_root,
        )
        
        # Initialize safety checker
        safety = SafetyChecker(
            allowed_domains=self.config.allowed_domains,
            allowed_actions=self.config.get('safety.action_whitelist', [
                'navigate', 'click', 'type', 'screenshot', 'wait', 'scroll', 'hover'
            ]),
            max_actions=self.config.get('safety.max_actions_per_test', 100),
        )
        
        try:
            # Execute test steps
            executor = TestExecutor(
                safety=safety,
                audit=audit,
                evidence_dir=task_evidence_dir,
                timeout=self.config.execution_timeout,
            )
            
            execution_result = executor.execute_steps(
                steps=task.test_instructions,
                target_url=task.target_url,
            )
            
            # Compile evidence
            evidence = self.evidence_capture.compile_evidence(
                task_id=task.task_id,
                acceptance_criteria=task.story.acceptance_criteria,
                expected_outcome=task.expected_outcome,
                execution_result=execution_result,
            )
            
            # Save evidence
            self.evidence_capture.save_evidence(task.task_id, evidence)
            
            # Get AI verdict
            evaluator = AIEvaluator(
                api_key=os.environ.get('OPENAI_API_KEY', ''),
                model=self.config.evaluator_model,
                audit=audit,
                verdicts_dir=self.config.verdicts_root,
            )
            
            verdict = evaluator.evaluate(evidence)
            
            logger.info(
                "verdict_received",
                task_id=task.task_id,
                verdict=verdict.result,
                confidence=verdict.confidence,
            )
            
            # Submit verdict to QAQueue
            self.consumer.submit_verdict(
                task_id=task.task_id,
                verdict=verdict.result,
                confidence=verdict.confidence,
                reasoning=verdict.reasoning,
                evidence_paths=[str(task_evidence_dir)],
            )
            
            # Publish to event bus
            if self.event_bus:
                verdict_data = {
                    "confidence": verdict.confidence,
                    "reasoning": verdict.reasoning,
                    "observations": verdict.observations,
                    "evidence_path": str(task_evidence_dir),
                }
                
                if verdict.result == "PASS":
                    self.event_bus.publish_pass(
                        task_id=task.task_id,
                        verdict_data=verdict_data,
                        correlation_id=task.correlation_id,
                    )
                else:
                    self.event_bus.publish_fail(
                        task_id=task.task_id,
                        verdict_data=verdict_data,
                        correlation_id=task.correlation_id,
                    )
                
                audit.log_event_publish(
                    f"{'piper.task.confirmed' if verdict.result == 'PASS' else 'devbacklog.task.failed'}"
                )
        
        except Exception as e:
            logger.error("task_failed", task_id=task.task_id, error=str(e))
            audit.log_action("error", {"message": str(e)}, success=False, error=str(e))
        
        finally:
            audit.close()
            safety.reset()
    
    def run_once(self) -> None:
        """Process a single task and exit."""
        logger.info("running_once")
        
        task = self.consumer.fetch_next_task()
        if task:
            if self.consumer.claim_task(task.task_id):
                self.process_task(task)
        else:
            logger.info("no_tasks_available")
    
    def run_forever(self) -> None:
        """Run the daemon loop."""
        logger.info("starting_daemon")
        
        # Handle shutdown signals
        def shutdown_handler(signum, frame):
            logger.info("shutdown_requested")
            self.running = False
        
        signal.signal(signal.SIGTERM, shutdown_handler)
        signal.signal(signal.SIGINT, shutdown_handler)
        
        # Connect to services
        if self.event_bus:
            self.event_bus.connect()
        
        self.display.start()
        
        try:
            while self.running:
                task = self.consumer.fetch_next_task()
                
                if task:
                    if self.consumer.claim_task(task.task_id):
                        self.process_task(task)
                
                if self.running:
                    import time
                    time.sleep(self.config.qaqueue_poll_interval)
        
        finally:
            self.display.stop()
            if self.event_bus:
                self.event_bus.disconnect()
            self.consumer.close()
            
            logger.info("daemon_stopped")
    
    def start(self, once: bool = False) -> None:
        """Start the daemon."""
        if once:
            self.run_once()
        else:
            self.run_forever()


@click.command()
@click.option('--config', '-c', default=None, help='Path to config.yaml')
@click.option('--once', is_flag=True, help='Process one task and exit')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
def main(config: str, once: bool, verbose: bool):
    """Vera - Visual QA Agent daemon."""
    try:
        cfg = Config(config)
        daemon = VeraDaemon(cfg, verbose=verbose)
        daemon.start(once=once)
    except Exception as e:
        logger.error("startup_failed", error=str(e))
        sys.exit(1)


if __name__ == '__main__':
    main()
