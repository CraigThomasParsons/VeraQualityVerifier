# Vera: Visual QA Agent

Vera is the **visual quality assurance agent** for the CCDF (Context Controlled Development Factory). She performs automated UI testing by controlling keyboard/mouse, capturing screenshots, and sending evidence to GPT 5.2 for evaluation.

## ⚠️ Security Warning

Vera has **dangerous capabilities**:
- Root access (for display control)
- Keyboard/mouse automation
- Screenshot capture

She MUST run in an isolated VM/container with read-only host mounts.

## Architecture

```
QAQueue (task with acceptance criteria)
    ↓
Vera (consumes task via API)
    ↓
Test Executor (keyboard/mouse automation)
    ↓
Evidence Capture (screenshots)
    ↓
AI Evaluator (GPT 5.2)
    ↓
Result Router
    ├── PASS → piper.task.confirmed
    └── FAIL → devbacklog.task.failed
```

## Directory Structure

```
Vera/
├── bin/
│   ├── vera_daemon.py           # Main systemd service
│   ├── task_consumer.py         # Pulls from QAQueue API
│   ├── test_executor.py         # Keyboard/mouse automation
│   ├── evidence_capture.py      # Screenshot capture
│   ├── ai_evaluator.py          # GPT 5.2 API integration
│   └── lib/
│       ├── __init__.py
│       ├── display.py           # Virtual display management
│       ├── safety.py            # Read-only enforcement
│       ├── audit.py             # Action logging
│       └── event_bus.py         # RabbitMQ integration
├── evidence/                    # Screenshots per test run
├── verdicts/                    # GPT 5.2 responses
├── logs/                        # Full audit trail
├── systemd/
│   └── vera.service
├── config.yaml
├── requirements.txt
└── README.md
```

## Installation

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy and edit config
cp config.example.yaml config.yaml
vim config.yaml

# Install systemd service (as root)
sudo cp systemd/vera.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable vera
sudo systemctl start vera
```

## Configuration

See `config.yaml` for all options. Key settings:

```yaml
qaqueue:
  api_url: "http://qa.elasticgun.com:8008/api"

evaluator:
  provider: "openai"
  model: "gpt-5.2"

safety:
  readonly_mounts: true
  audit_logging: true
```

## Usage

### Manual Testing

```bash
# Run a single test
python bin/vera_daemon.py --once

# Run with verbose logging
python bin/vera_daemon.py --verbose
```

### As a Service

```bash
sudo systemctl start vera
sudo systemctl status vera
journalctl -u vera -f
```

## Safety Constraints

**Vera MUST:**
- Run in isolated VM/container
- Mount host filesystems as read-only
- Log every keyboard/mouse action
- Timeout after configurable limit
- Only interact with whitelisted domains

**Vera MUST NOT:**
- Write to any host filesystem
- Execute arbitrary shell commands
- Access network outside whitelist
- Bypass timeout limits
- Modify QAQueue/DevBacklog directly

## License

Part of CCDF - Context Controlled Development Factory
