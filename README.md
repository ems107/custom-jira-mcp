# Jira MCP (Model Context Protocol)

A custom MCP server that integrates Jira with Claude, allowing Claude to read issues, create new ones, add comments, and link issues.

## Setup

### 1. Install dependencies

```powershell
cd custom-jira-mcp
.venv\Scripts\pip install -r requirements.txt
```

### 2. Store credentials

Credentials are stored in **Windows Credential Manager** (encrypted, never in a plain-text file).

Run the setup script once:

```powershell
.venv\Scripts\python set_credentials.py
```

It will ask for:
- Jira URL (e.g. `https://your-instance.atlassian.net`)
- Email (your Atlassian account email)
- API Token — get one at https://id.atlassian.com/manage-profile/security/api-tokens

Run the script again at any time to update any value. You can also view/edit entries in **Control Panel → Credential Manager → Windows Credentials** (look for `custom-jira-mcp/*`).

**Alternative: environment variables** (useful for CI/servers):

```powershell
$env:JIRA_URL = "https://your-instance.atlassian.net"
$env:JIRA_EMAIL = "your-email@example.com"
$env:JIRA_API_TOKEN = "your-api-token"
```

### 3. Configure Claude Code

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

Claude Code launches the server automatically — no need to start it manually.

## Available Tools

Once configured, Claude can use these tools:

### **get_issue** — Get issue details
Full fields, comments, and custom fields. Input: `issue_key` (e.g. `PROJ-123`).

### **get_issue_comments** — Get all comments
Input: `issue_key`.

### **add_comment** — Add a comment
Inputs: `issue_key`, `comment`. Supports Markdown: `# H1`, `**bold**`, `*italic*`, `` `code` ``, fenced code blocks, `- lists`. Converted to Jira rich text automatically.

### **update_comment** — Edit a comment
Inputs: `issue_key`, `comment_id`, `comment`. Same Markdown support. Get `comment_id` from `get_issue` or `get_issue_comments`.

### **reply_to_comment** — Reply quoting original
Inputs: `issue_key`, `comment_id`, `reply`. Same Markdown support. Get `comment_id` from `get_issue` or `get_issue_comments`.

### **create_issue** — Create a new issue
Inputs: `project_key`, `issue_type` (type **name**, e.g. `"Task"`), `summary`, `description` (optional), `fields` (optional JSON string).
Use `get_create_meta` + `get_issue_type_fields` first to discover required fields. Description supports Markdown.

### **update_issue** — Update an existing issue
Inputs: `issue_key`, `summary` (optional), `description` (optional), `fields` (optional JSON string).
**Note**: `description` replaces the entire existing description. Description supports Markdown.

### **link_issues** — Link two issues
Inputs: `issue_key`, `target_key`, `link_type` (default: `"relates to"`).
Direction: `issue_key` → `target_key` (e.g. `"blocks"` means issue_key blocks target_key).
Common types: `"relates to"`, `"blocks"`, `"is blocked by"`, `"clones"`, `"is cloned by"`, `"duplicates"`, `"is duplicated by"`.

### **search_issues** — Search with JQL
Inputs: `jql`, `max_results` (optional, default 50).
Example: `project = PROJ AND status = Open AND assignee = currentUser()`

### **get_create_meta** — List issue types for a project
Input: `project_key`. Returns available issue type names and IDs.

### **get_issue_type_fields** — Get fields for an issue type
Inputs: `project_key`, `issue_type_id`. Returns required/optional fields and their allowed values.
Optional fields with >20 options are truncated — use `get_field_options` to expand them.

### **get_field_options** — Get all options for a field
Inputs: `project_key`, `issue_type_id`, `field_id`. Use when `get_issue_type_fields` shows `_truncated: true`.

## Architecture

- **server.py** — MCP server (FastMCP, stdio transport)
- **jira_client.py** — Jira REST API v3 wrapper
- **config.py** — Reads credentials from env vars or Windows Credential Manager (`keyring`)
- **set_credentials.py** — Interactive script to store/update credentials

## Troubleshooting

**"Missing Jira credentials"**
- Run `set_credentials.py` again and make sure all three values are entered.
- Or set environment variables `JIRA_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`.

**"401 Unauthorized"**
- Check your email and API token are correct.
- The token may have expired — generate a new one at https://id.atlassian.com/manage-profile/security/api-tokens and run `set_credentials.py` again.

**MCP server not appearing in Claude Code**
- Verify the `command` path in `.claude/settings.json` points to `.venv\Scripts\python.exe`.
- Check dependencies are installed: `.venv\Scripts\pip list | findstr keyring`.
- Test manually: `.venv\Scripts\python.exe server.py`.

**"Invalid JQL"**
- Test your query directly at: `https://your-instance.atlassian.net/issues/?jql=<query>`
