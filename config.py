import json
import os
from pathlib import Path

CONFIG_FILE = Path(__file__).parent / "config.local.json"

def load_config():
    if not CONFIG_FILE.exists():
        raise FileNotFoundError(
            f"config.local.json not found. "
            f"Copy config.example.json to config.local.json and fill in your Jira credentials."
        )

    with open(CONFIG_FILE, 'r') as f:
        return json.load(f)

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
