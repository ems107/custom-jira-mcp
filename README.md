# Jira MCP (Model Context Protocol)

A custom MCP server that integrates Jira with Claude, allowing Claude to read issues, create new ones, add comments, and link issues.

## Setup

### 1. Install dependencies

```bash
cd custom-jira-mcp
pip install -r requirements.txt
```

### 2. Configure credentials

Credentials are stored outside this repository for security. Choose one option:

#### Option A: Config file (recommended for local development)

1. Create the directory (Windows):
```bash
mkdir $env:USERPROFILE\.custom-jira-mcp
```

Or (Mac/Linux):
```bash
mkdir ~/.custom-jira-mcp
```

2. Copy the template:
```bash
cp config.example.json ~/.custom-jira-mcp/config.json
```

3. Edit `~/.custom-jira-mcp/config.json` with your Jira details:
```json
{
  "jira": {
    "url": "https://your-domain.atlassian.net",
    "email": "your-email@example.com",
    "api_token": "your-jira-api-token"
  },
  "server": {
    "host": "127.0.0.1",
    "port": 3000
  }
}
```

#### Option B: Environment variables (for servers/CI)

Set these environment variables before running the server:
```bash
$env:JIRA_URL = "https://your-domain.atlassian.net"
$env:JIRA_EMAIL = "your-email@example.com"
$env:JIRA_API_TOKEN = "your-api-token"
```

#### Getting Jira API Token

1. Go to https://id.atlassian.com/manage-profile/security/api-tokens
2. Click "Create API token"
3. Copy the token to your config file or environment variable

### 3. Start the server

```bash
python server.py
```

You should see:
```
Starting Jira MCP server on 127.0.0.1:3000
```

## Configure Claude Code to use the MCP

Add this to `.claude/settings.json`:

```json
{
  "mcps": {
    "jira": {
      "command": "python",
      "args": [
        "C:\\absolute\\path\\to\\custom-jira-mcp\\server.py"
      ]
    }
  }
}
```

Or edit it with the `/update-config` skill:

```
/update-config
```

## Available Tools

Once configured, Claude can use these tools:

### 1. **get_issue** - Get issue details
```
Get an issue with all fields, comments, and custom fields
Input: issue_key (e.g., "PROJ-123")
```

### 2. **get_issue_comments** - Get all comments
```
Get all comments on an issue
Input: issue_key
```

### 3. **add_comment** - Add a comment
```
Add a new comment to an issue
Inputs: issue_key, comment (text)
```

### 4. **update_comment** - Update a comment
```
Edit an existing comment
Inputs: issue_key, comment_id, comment (new text)
```

### 5. **create_issue** - Create new issue
```
Create a new issue in Jira
Inputs: project_key, issue_type, summary, description (optional), fields (optional)
Example: Create a Bug in PROJECT named "Login broken" 
```

### 6. **link_issues** - Link two issues
```
Link two issues together
Inputs: issue_key, target_key, link_type (default: "relates to")
Link types: "relates to", "is blocked by", "blocks", "is cloned by", "clones", etc.
```

### 7. **search_issues** - Search with JQL
```
Search issues using Jira Query Language
Inputs: jql (query), max_results (optional, default 50)
Example JQL: "project = PROJ AND status = Open AND assignee = currentUser()"
```

## Architecture

- **server.py** - Flask server implementing MCP protocol
- **jira_client.py** - Jira API client (wrapper around requests)
- **config.py** - Configuration loader (reads from env vars or ~/.custom-jira-mcp/config.json)
- **config.example.json** - Template for credentials (never commit actual credentials)

## Future: Running with hooks

Once stable, you can configure Claude Code to auto-start/stop the server:

```json
{
  "hooks": {
    "startup": "python ./custom-jira-mcp/server.py",
    "shutdown": "taskkill /F /IM python.exe"
  }
}
```

Or for Mac/Linux:

```json
{
  "hooks": {
    "startup": "python ./custom-jira-mcp/server.py &",
    "shutdown": "pkill -f 'python.*server.py'"
  }
}
```

## Troubleshooting

**"No credentials found"**
- Option A: Create `~/.custom-jira-mcp/config.json` (copy from `config.example.json` as template)
- Option B: Set environment variables `JIRA_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`

**"401 Unauthorized"**
- Check that your email and API token are correct in `~/.custom-jira-mcp/config.json` or environment variables
- Make sure the token hasn't expired (regenerate if needed)

**"Connection refused"**
- Make sure the server is running: `python server.py`
- Check that port 3000 is not in use

**"Invalid JQL"**
- Check your JQL syntax at: https://your-domain.atlassian.net/issues/?jql=
