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
├── config.py              — Configuration loader (reads env vars or Windows Credential Manager)
├── set_credentials.py     — One-time script to store credentials in Windows Credential Manager
├── requirements.txt       — Python dependencies (mcp, requests, keyring)
├── .venv/                 — Virtual environment (not committed)
├── .gitignore             — Prevents accidental credential leaks
└── README.md              — User-facing setup instructions
```

## How It Works

### Startup Flow
1. Claude Code spawns `server.py` using the venv Python (stdio transport)
2. `server.py` calls `config.py` to load credentials from:
   - Environment variables (JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN) if available, OR
   - Windows Credential Manager (via `keyring`) using service name `custom-jira-mcp`
3. `server.py` creates a `JiraClient` instance with those credentials
4. MCP server is ready — Claude Code communicates via stdin/stdout

### Request Flow (Claude → Jira)
1. Claude Code sends a JSON-RPC message via stdin (e.g., `tools/call` for `create_issue`)
2. `server.py` receives it and routes to the appropriate tool function
3. The tool calls `jira_client` methods
4. `jira_client` makes HTTP calls to Jira API using basic auth (email + API token)
5. Result is returned as JSON to Claude Code via stdout

### Data Flow Security
- **Credentials**: Stored in Windows Credential Manager (encrypted with DPAPI, tied to your Windows session) OR environment variables. Never in a plain-text file, never committed to git.
- **Claude**: Receives results as text/JSON. Cannot read Credential Manager directly — only via explicit commands the user must approve.
- **Jira**: Called with basic auth (HTTP Basic with email + API token per Jira Cloud spec).

## Available Tools

### get_issue(issue_key)
Fetches full issue details including:
- Summary, description (plain text), status, assignee, reporter
- Non-null custom fields
- Comments (with author, timestamp, ID; body converted to plain text)
- Changelog is NOT fetched by default; pass `expand="changelog"` explicitly if needed

### get_issue_comments(issue_key)
Returns only the comments array for an issue. Comment bodies are plain text.

### add_comment(issue_key, comment)
Adds a new comment. Supports Markdown: `# H1`, `## H2`, `**bold**`, `*italic*`, `` `code` ``, fenced code blocks, `- lists`. Markdown is converted to ADF automatically.

### update_comment(issue_key, comment_id, comment)
Replaces an existing comment body. Same Markdown support as `add_comment`. Get `comment_id` from `get_issue` or `get_issue_comments`.

### reply_to_comment(issue_key, comment_id, reply)
Adds a comment quoting the original. Same Markdown support as `add_comment`. Get `comment_id` from `get_issue` or `get_issue_comments`.

### create_issue(project_key, issue_type, summary, description?, fields?)
Creates a new issue. `issue_type` must be the type **name** (e.g. "Task", "Bug") — not the ID.
`fields` is an optional JSON string with additional custom fields.
Use `get_create_meta` + `get_issue_type_fields` first to discover required fields and valid values.
Description supports Markdown (same syntax as `add_comment`).

### update_issue(issue_key, summary?, description?, fields?)
Updates an existing issue. All parameters optional. **Warning**: `description` replaces the entire existing description — fetch it first with `get_issue` if you need to preserve content.
Description supports Markdown (same syntax as `add_comment`).

### link_issues(issue_key, target_key, link_type?)
Links two issues. Direction: `issue_key` → `target_key` (e.g. `link_type="blocks"` means issue_key blocks target_key).
Common link types: "relates to", "blocks", "is blocked by", "clones", "is cloned by", "duplicates", "is duplicated by".

### search_issues(jql, max_results?)
Searches using JQL. Returns key, summary, status, issuetype, priority and assignee for each match.

### get_create_meta(project_key)
Returns the list of available issue types for a project (name + id). Use before `create_issue` to know valid `issue_type` values.

### get_issue_type_fields(project_key, issue_type_id)
Returns fields available for a specific issue type, including which are required and their allowed values.
Optional fields with >20 allowed values are truncated (`_truncated: true`). Use `get_field_options` to expand them.

### get_field_options(project_key, issue_type_id, field_id)
Returns all allowed values for a specific field. Use when `get_issue_type_fields` shows `_truncated: true`.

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

### 3. Store credentials in Windows Credential Manager
```powershell
.venv\Scripts\python set_credentials.py
```

The script asks for URL, email and API token interactively and stores them encrypted in Windows Credential Manager. Run it again at any time to update any value.

**To get an API token**:
1. Go to https://id.atlassian.com/manage-profile/security/api-tokens
2. Click "Create API token"
3. Paste it when `set_credentials.py` asks for it

**Alternative: Use environment variables** instead of Credential Manager:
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
Configuration is immutable after load. If you update credentials (via `set_credentials.py` or environment variables), restart Claude Code to reload the server.

The config loader checks in this order:
1. Environment variables (JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN)
2. Windows Credential Manager — service `custom-jira-mcp`, keys `url` / `email` / `api_token`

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
- Option A: Run `set_credentials.py` to store them in Windows Credential Manager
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

- **Credentials rotation**: If you rotate your Jira API token, run `set_credentials.py` again (or update your environment variables) and restart Claude Code
- **Error handling**: HTTP errors include the full Jira response body, so validation messages (e.g. missing required fields) are visible
- **Rate limits**: Jira Cloud has rate limits (~10 req/sec). Excessive tool use could hit them.
- **API version**: Uses Jira REST API v3 (latest, preferred over v2). Before implementing or modifying any API call, verify the exact endpoint URL and parameters in the official docs (https://developer.atlassian.com/cloud/jira/platform/rest/v3/) — do not guess or assume based on patterns from other endpoints.
- **Rich text format**: Descriptions and comments accept Markdown. The client converts it to Atlassian Document Format (ADF) automatically. Supported: headings, bold, italic, inline code, fenced code blocks, bullet lists, ordered lists, links.
