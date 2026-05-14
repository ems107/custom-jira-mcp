# Jira MCP (Model Context Protocol)

A custom MCP server that integrates Jira with Claude, allowing Claude to read issues, create new ones, add comments, and link issues.

## Setup

### 1. Install dependencies

```bash
cd custom-jira-mcp
pip install -r requirements.txt
```

### 2. Configure credentials

Copy `config.example.json` to `config.local.json`:

```bash
cp config.example.json config.local.json
```

Edit `config.local.json` with your Jira details:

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

#### Getting Jira API Token

1. Go to https://id.atlassian.com/manage-profile/security/api-tokens
2. Click "Create API token"
3. Copy the token to `config.local.json`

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
- **config.py** - Configuration loader
- **config.local.json** - Your credentials (gitignored, never committed)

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

**"config.local.json not found"**
- Copy `config.example.json` to `config.local.json` and fill in your credentials

**"401 Unauthorized"**
- Check that your email and API token are correct in `config.local.json`
- Make sure the token hasn't expired (regenerate if needed)

**"Connection refused"**
- Make sure the server is running: `python server.py`
- Check that port 3000 is not in use

**"Invalid JQL"**
- Check your JQL syntax at: https://your-domain.atlassian.net/issues/?jql=
