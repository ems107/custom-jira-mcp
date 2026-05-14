# custom-jira-mcp — Jira MCP Server

## Overview

A custom **Model Context Protocol (MCP)** server that bridges Claude with Jira, enabling Claude to read issues, create new ones, add/edit comments, link issues, and search using JQL.

**Key point**: This is a *local HTTP server* that Claude connects to. The server handles all Jira API calls; Claude never sees your credentials.

## What is an MCP?

A Model Context Protocol server is an HTTP server that exposes "tools" to Claude. When you tell Claude to use a tool, it:
1. Sends a JSON request to the MCP server
2. The server executes the action (e.g., creates a Jira issue)
3. The server returns the result to Claude

**Architecture**:
```
Claude ←→ MCP Server (this repo) ←→ Jira API
```

## Project Structure

```
custom-jira-mcp/
├── server.py              — Flask HTTP server, implements MCP protocol
├── jira_client.py         — Jira API wrapper (requests library)
├── config.py              — Configuration loader (reads config.local.json)
├── config.example.json    — Template for credentials (check this in)
├── config.local.json      — YOUR credentials (gitignored, never commit)
├── requirements.txt       — Python dependencies (Flask, requests)
├── .gitignore             — Prevents accidental credential leaks
└── README.md              — User-facing setup instructions
```

## How It Works

### Startup Flow
1. User runs `python server.py`
2. `server.py` calls `config.py` to load credentials from `config.local.json`
3. `server.py` creates a `JiraClient` instance with those credentials
4. Flask server starts on `127.0.0.1:3000`, ready for requests

### Request Flow (Claude → Jira)
1. Claude sends JSON-RPC request to `POST /mcp` (e.g., `{"method": "tools/call", "params": {"name": "create_issue", ...}}`)
2. `server.py` receives it in `handle_mcp()`
3. Routes to `handle_tool_call()` → calls `jira_client` methods
4. `jira_client` makes HTTP calls to Jira API using basic auth (email + API token)
5. Returns result as JSON to Claude

### Data Flow Security
- **Credentials**: Stored locally in `config.local.json` (gitignored). Never leave the MCP server.
- **Claude**: Receives results as text/JSON, never sees credentials.
- **Jira**: Called with basic auth (HTTP Basic with email + API token per Jira Cloud spec).

## Available Tools

### get_issue(issue_key)
Fetches full issue details including:
- Summary, description, status, assignee, reporter
- All custom fields
- Comments (with author, timestamp, ID)
- Changelog

### get_issue_comments(issue_key)
Returns only the comments array for an issue.

### add_comment(issue_key, comment)
Adds a new comment. Text is converted to Jira's rich-text format (ADF).

### update_comment(issue_key, comment_id, comment)
Edits an existing comment.

### create_issue(project_key, issue_type, summary, description?, fields?)
Creates a new issue. Optional fields for custom fields (e.g., assignee, priority, labels).

### link_issues(issue_key, target_key, link_type?)
Links two issues. Common link types: "relates to", "is blocked by", "blocks", "is cloned by", "clones".

### search_issues(jql, max_results?)
Searches using JQL. Returns issues matching the query.

## Setup & Installation

### 1. Install Python dependencies
```powershell
cd custom-jira-mcp
pip install -r requirements.txt
```

### 2. Create config from template
```powershell
cp config.example.json config.local.json
```

### 3. Fill in credentials
Edit `config.local.json`:
```json
{
  "jira": {
    "url": "https://your-instance.atlassian.net",
    "email": "your-email@example.com",
    "api_token": "your-api-token-from-atlassian"
  },
  "server": {
    "host": "127.0.0.1",
    "port": 3000
  }
}
```

**To get API token**:
1. Go to https://id.atlassian.com/manage-profile/security/api-tokens
2. Click "Create API token"
3. Paste into `config.local.json`

### 4. Start the server
```powershell
python server.py
```

Expected output:
```
Starting Jira MCP server on 127.0.0.1:3000
 * Running on http://127.0.0.1:3000
```

### 5. Configure Claude Code
Add to `.claude/settings.json`:
```json
{
  "mcps": {
    "jira": {
      "command": "python",
      "args": [
        "C:\\Users\\edgar\\git\\OrchardCore.DistribWebAPI_0\\custom-jira-mcp\\server.py"
      ]
    }
  }
}
```

Or use `/update-config` skill and follow the prompts.

## Code Patterns

### JiraClient
All Jira API calls go through `JiraClient` class:
```python
client = JiraClient(url, email, api_token)
issue = client.get_issue("PROJ-123")
client.add_comment("PROJ-123", "My comment")
```

### Config Management
Configuration is immutable after load. If you change `config.local.json`, restart the server.

```python
from config import get_jira_config, get_server_config
jira_cfg = get_jira_config()  # Returns dict with url, email, api_token
srv_cfg = get_server_config()  # Returns dict with host, port
```

### MCP Protocol
The server implements a simplified MCP protocol via JSON-RPC:
- `POST /mcp` — main request handler
- Request: `{"method": "tools/call", "params": {"name": "...", "arguments": {...}}}`
- Response: `{"content": [{"type": "text", "text": "..."}]}`

## Troubleshooting

### "config.local.json not found"
- Copy `config.example.json` to `config.local.json`
- Fill in all required fields (url, email, api_token)

### "401 Unauthorized" from Jira
- Check email is correct (often your Atlassian email, not display name)
- Verify API token is correct and hasn't expired
- Generate a new token if needed at https://id.atlassian.com/manage-profile/security/api-tokens

### "Connection refused" when Claude tries to connect
- Ensure server is running: `python server.py`
- Verify port 3000 is not in use: `netstat -ano | findstr :3000` (Windows)
- Check firewall isn't blocking 127.0.0.1:3000

### "Invalid JQL" when searching
- Test your JQL in Jira directly at: `https://your-instance.atlassian.net/issues/?jql=<query>`
- Common pattern: `project = PROJ AND status = Open`

## Future Improvements

### Auto-start with Claude Code (Hooks)
Once stable, this can be configured to launch automatically:

```json
{
  "hooks": {
    "startup": "python ./custom-jira-mcp/server.py",
    "shutdown": "taskkill /F /IM python.exe /FI \"WINDOWTITLE eq *jira*\""
  }
}
```

This would launch the server when Claude Code starts and shut it down when you close Claude.

### Remote Deployment
Can be deployed to AWS Lambda, DigitalOcean, or any cloud provider. Would require:
- Environment variables for credentials (instead of config.local.json)
- HTTPS + authentication token for the server endpoint
- Different `mcps` config in settings.json (remote URL instead of local command)

### Extended Features
- Issue transitions (move through workflow)
- Upload attachments
- Webhook notifications from Jira
- Bulk operations (create multiple issues, batch link)
- Custom field type support (more than basic fields)

## Running Locally vs Remote

**Local (current setup)**
- Pros: Easy to develop, no infrastructure, debug locally, free
- Cons: Must be running on your machine, port 3000 occupied, can't use from other devices
- Best for: Development, personal use, private Jira instance

**Remote (future)**
- Pros: Always available, works from anywhere, can share with team
- Cons: Need to manage server, pay for hosting, more complex deployment, credentials on server
- Best for: Team usage, production integrations, when you need it always-on

See README.md for remote deployment notes.

## Notes for Future Work

- **Credentials rotation**: If you rotate your Jira API token, update `config.local.json` and restart
- **Error handling**: Server returns Jira API errors as-is; Claude can interpret them
- **Rate limits**: Jira Cloud has rate limits (~10 req/sec). Excessive tool use could hit them.
- **API version**: Uses Jira REST API v3 (latest, preferred over v2)
- **Rich text format**: Comments use Atlassian Document Format (ADF). Plain text is wrapped automatically.
