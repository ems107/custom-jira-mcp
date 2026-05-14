# custom-jira-mcp — Jira MCP Server

## Overview

A custom **Model Context Protocol (MCP)** server that bridges Claude with Jira, enabling Claude to read issues, create new ones, add/edit comments, link issues, and search using JQL.

**Key point**: Claude Code launches this server automatically as a subprocess (stdio transport). The server handles all Jira API calls; Claude never sees your credentials.

## What is an MCP?

A Model Context Protocol server exposes "tools" to Claude. When you tell Claude to use a tool, it:
1. Sends a JSON-RPC message to the MCP server via stdin/stdout
2. The server executes the action (e.g., creates a Jira issue)
3. The server returns the result to Claude

**Architecture**:
```
Claude Code ←→ MCP Server (stdio) ←→ Jira API
```

## Project Structure

```
custom-jira-mcp/
├── server.py              — MCP server (mcp library, stdio transport)
├── jira_client.py         — Jira API wrapper (requests library)
├── config.py              — Configuration loader (reads env vars or ~/.custom-jira-mcp/config.json)
├── config.example.json    — Template for credentials (reference only, check this in)
├── requirements.txt       — Python dependencies (mcp, requests)
├── .venv/                 — Virtual environment (not committed)
├── .gitignore             — Prevents accidental credential leaks
└── README.md              — User-facing setup instructions

Note: Your actual credentials go in ~/.custom-jira-mcp/config.json (outside this repo)
```

## How It Works

### Startup Flow
1. Claude Code spawns `server.py` using the venv Python (stdio transport)
2. `server.py` calls `config.py` to load credentials from:
   - Environment variables (JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN) if available, OR
   - `~/.custom-jira-mcp/config.json` if it exists
3. `server.py` creates a `JiraClient` instance with those credentials
4. MCP server is ready — Claude Code communicates via stdin/stdout

### Request Flow (Claude → Jira)
1. Claude Code sends a JSON-RPC message via stdin (e.g., `tools/call` for `create_issue`)
2. `server.py` receives it and routes to the appropriate tool function
3. The tool calls `jira_client` methods
4. `jira_client` makes HTTP calls to Jira API using basic auth (email + API token)
5. Result is returned as JSON to Claude Code via stdout

### Data Flow Security
- **Credentials**: Stored in environment variables OR `~/.custom-jira-mcp/config.json` (outside repo). Never leave the MCP server, never committed to git.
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
Creates a new issue. `fields` is an optional JSON string with additional custom fields.

### link_issues(issue_key, target_key, link_type?)
Links two issues. Common link types: "relates to", "is blocked by", "blocks", "is cloned by", "clones".

### search_issues(jql, max_results?)
Searches using JQL. Returns issues matching the query.

## Setup & Installation

### 1. Create the virtual environment (once)
```powershell
cd C:\Users\edgar\git\custom-jira-mcp_0
python -m venv .venv
```

### 2. Install dependencies
```powershell
.venv\Scripts\pip install -r requirements.txt
```

### 3. Create credentials directory and config file
```powershell
mkdir $env:USERPROFILE\.custom-jira-mcp
copy config.example.json $env:USERPROFILE\.custom-jira-mcp\config.json
```

### 4. Fill in credentials
Edit `~/.custom-jira-mcp/config.json`:
```json
{
  "jira": {
    "url": "https://your-instance.atlassian.net",
    "email": "your-email@example.com",
    "api_token": "your-api-token-from-atlassian"
  }
}
```

**To get API token**:
1. Go to https://id.atlassian.com/manage-profile/security/api-tokens
2. Click "Create API token"
3. Paste into `~/.custom-jira-mcp/config.json`

**Alternative: Use environment variables** instead of config file:
```powershell
$env:JIRA_URL = "https://your-instance.atlassian.net"
$env:JIRA_EMAIL = "your-email@example.com"
$env:JIRA_API_TOKEN = "your-api-token"
```

### 5. Configure Claude Code
Add to `.claude/settings.json` (use the venv Python, not the system one):
```json
{
  "mcps": {
    "jira": {
      "command": "C:\\Users\\edgar\\git\\custom-jira-mcp_0\\.venv\\Scripts\\python.exe",
      "args": [
        "C:\\Users\\edgar\\git\\custom-jira-mcp_0\\server.py"
      ]
    }
  }
}
```

Claude Code will launch the server automatically — no need to start it manually.

## Code Patterns

### JiraClient
All Jira API calls go through `JiraClient` class:
```python
client = JiraClient(url, email, api_token)
issue = client.get_issue("PROJ-123")
client.add_comment("PROJ-123", "My comment")
```

### Config Management
Configuration is immutable after load. If you change `~/.custom-jira-mcp/config.json` or environment variables, restart Claude Code to reload the server.

The config loader checks in this order:
1. Environment variables (JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN)
2. Config file at `~/.custom-jira-mcp/config.json`

```python
from config import get_jira_config
jira_cfg = get_jira_config()  # Returns dict with url, email, api_token
```

### MCP Protocol
The server uses the `mcp` Python library with `FastMCP`:
- Tools are registered with `@mcp.tool()` decorators
- Transport is stdio (stdin/stdout) — Claude Code manages the process lifecycle
- No HTTP server, no port binding

## Troubleshooting

### "No credentials found"
- Option A: Create `~/.custom-jira-mcp/config.json` from the `config.example.json` template
- Option B: Set environment variables JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN

### "401 Unauthorized" from Jira
- Check email is correct (often your Atlassian email, not display name)
- Verify API token is correct and hasn't expired
- Generate a new token if needed at https://id.atlassian.com/manage-profile/security/api-tokens

### MCP server not appearing in Claude Code
- Check the `command` path in `.claude/settings.json` points to the venv Python (`.venv\Scripts\python.exe`)
- Verify the venv has dependencies installed: `.venv\Scripts\pip list`
- Check for errors: run `.venv\Scripts\python.exe server.py` manually in a terminal

### "Invalid JQL" when searching
- Test your JQL in Jira directly at: `https://your-instance.atlassian.net/issues/?jql=<query>`
- Common pattern: `project = PROJ AND status = Open`

## Future Improvements

### Extended Features
- Issue transitions (move through workflow)
- Upload attachments
- Webhook notifications from Jira
- Bulk operations (create multiple issues, batch link)
- Custom field type support (more than basic fields)

## Notes for Future Work

- **Credentials rotation**: If you rotate your Jira API token, update `~/.custom-jira-mcp/config.json` or your environment variables and restart Claude Code
- **Error handling**: Server returns Jira API errors as-is; Claude can interpret them
- **Rate limits**: Jira Cloud has rate limits (~10 req/sec). Excessive tool use could hit them.
- **API version**: Uses Jira REST API v3 (latest, preferred over v2)
- **Rich text format**: Comments use Atlassian Document Format (ADF). Plain text is wrapped automatically.
