import json
import os
from pathlib import Path

CONFIG_DIR = Path.home() / ".custom-jira-mcp"
CONFIG_FILE = CONFIG_DIR / "config.json"

def load_config():
    # Priority 1: Environment variables
    if os.environ.get("JIRA_URL") and os.environ.get("JIRA_EMAIL") and os.environ.get("JIRA_API_TOKEN"):
        return {
            "jira": {
                "url": os.environ["JIRA_URL"],
                "email": os.environ["JIRA_EMAIL"],
                "api_token": os.environ["JIRA_API_TOKEN"],
            },
            "server": {
                "host": os.environ.get("MCP_HOST", "127.0.0.1"),
                "port": int(os.environ.get("MCP_PORT", "3000")),
            }
        }

    # Priority 2: Config file in home directory
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, 'r') as f:
            return json.load(f)

    raise FileNotFoundError(
        f"No credentials found.\n"
        f"Option 1: Create {CONFIG_FILE} with your credentials (use config.example.json as template).\n"
        f"Option 2: Set environment variables JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN."
    )

def get_jira_config():
    config = load_config()
    jira = config.get('jira', {})

    required_fields = ['url', 'email', 'api_token']
    for field in required_fields:
        if not jira.get(field):
            raise ValueError(f"Missing required Jira config field: {field}")

    return jira

def get_server_config():
    config = load_config()
    return config.get('server', {'host': '127.0.0.1', 'port': 3000})
