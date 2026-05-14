import os

import keyring

SERVICE_NAME = "custom-jira-mcp"


def get_jira_config():
    url = os.environ.get("JIRA_URL") or keyring.get_password(SERVICE_NAME, "url")
    email = os.environ.get("JIRA_EMAIL") or keyring.get_password(SERVICE_NAME, "email")
    api_token = os.environ.get("JIRA_API_TOKEN") or keyring.get_password(SERVICE_NAME, "api_token")

    missing = [k for k, v in {"url": url, "email": email, "api_token": api_token}.items() if not v]
    if missing:
        raise ValueError(
            f"Missing Jira credentials: {', '.join(missing)}.\n"
            f"Run set_credentials.py to store them in Windows Credential Manager.\n"
            f"Or set environment variables: JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN."
        )

    return {"url": url, "email": email, "api_token": api_token}
