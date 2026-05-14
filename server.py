#!/usr/bin/env python3
import json
import sys
from mcp.server.fastmcp import FastMCP
from jira_client import JiraClient
from config import get_jira_config

try:
    jira_config = get_jira_config()
    jira = JiraClient(
        url=jira_config['url'],
        email=jira_config['email'],
        api_token=jira_config['api_token']
    )
except Exception as e:
    print(f"Error initializing Jira client: {e}", file=sys.stderr)
    sys.exit(1)

mcp = FastMCP("Jira MCP")


@mcp.tool()
def get_issue(issue_key: str) -> str:
    """Get an issue with all details including comments and custom fields"""
    return json.dumps(jira.get_issue(issue_key), indent=2)


@mcp.tool()
def get_issue_comments(issue_key: str) -> str:
    """Get all comments for an issue"""
    return json.dumps(jira.get_issue_comments(issue_key), indent=2)


@mcp.tool()
def add_comment(issue_key: str, comment: str) -> str:
    """Add a comment to an issue. The comment text supports Markdown formatting:
    headings (# H1, ## H2), **bold**, *italic*, `inline code`, fenced code blocks (```lang),
    and bullet lists (- item). Markdown is automatically converted to Jira's rich text format."""
    return json.dumps(jira.add_comment(issue_key, comment), indent=2)


@mcp.tool()
def update_comment(issue_key: str, comment_id: str, comment: str) -> str:
    """Update an existing comment on an issue. The comment text supports Markdown formatting:
    headings (# H1, ## H2), **bold**, *italic*, `inline code`, fenced code blocks (```lang),
    and bullet lists (- item). Markdown is automatically converted to Jira's rich text format."""
    return json.dumps(jira.update_comment(issue_key, comment_id, comment), indent=2)


@mcp.tool()
def create_issue(project_key: str, issue_type: str, summary: str,
                 description: str = "", fields: str = "") -> str:
    """Create a new issue. fields is an optional JSON string with additional custom fields.
    The description supports Markdown formatting: headings (# H1, ## H2), **bold**, *italic*,
    `inline code`, fenced code blocks (```lang), and bullet lists (- item).
    Markdown is automatically converted to Jira's rich text format."""
    parsed_fields = json.loads(fields) if fields else None
    return json.dumps(
        jira.create_issue(project_key, issue_type, summary, description or None, parsed_fields),
        indent=2
    )


@mcp.tool()
def link_issues(issue_key: str, target_key: str, link_type: str = "relates to") -> str:
    """Link two issues together. Common link types: 'relates to', 'blocks', 'is blocked by'"""
    return json.dumps(jira.link_issues(issue_key, target_key, link_type), indent=2)


@mcp.tool()
def update_issue(issue_key: str, summary: str = "", description: str = "", fields: str = "") -> str:
    """Update an existing issue. Provide summary, description, or fields (JSON string with extra Jira fields).
    The description supports Markdown formatting: headings (# H1, ## H2), **bold**, *italic*,
    `inline code`, fenced code blocks (```lang), and bullet lists (- item).
    Markdown is automatically converted to Jira's rich text format."""
    parsed_fields = json.loads(fields) if fields else None
    result = jira.update_issue(issue_key, summary or None, description or None, parsed_fields)
    return json.dumps(result if result else {"status": "updated"}, indent=2)


@mcp.tool()
def reply_to_comment(issue_key: str, comment_id: str, reply: str) -> str:
    """Reply to an existing comment, quoting the original text. The reply supports Markdown formatting:
    headings (# H1, ## H2), **bold**, *italic*, `inline code`, fenced code blocks (```lang),
    and bullet lists (- item). Markdown is automatically converted to Jira's rich text format."""
    return json.dumps(jira.reply_to_comment(issue_key, comment_id, reply), indent=2)


@mcp.tool()
def get_create_meta(project_key: str) -> str:
    """Get available issue types for a project"""
    return json.dumps(jira.get_create_meta(project_key), indent=2)


@mcp.tool()
def get_issue_type_fields(project_key: str, issue_type_id: str) -> str:
    """Get fields for a specific issue type (use get_create_meta first to get the issue type ID).
    Required fields always include all allowedValues. Optional fields with more than 20 options
    are truncated and marked with _truncated: true — use get_field_options to get the full list."""
    return json.dumps(jira.get_issue_type_fields(project_key, issue_type_id), indent=2)


@mcp.tool()
def get_field_options(project_key: str, issue_type_id: str, field_id: str) -> str:
    """Get all allowed values for a specific field of an issue type. Use when get_issue_type_fields
    returns _truncated: true for a field you need."""
    return json.dumps(jira.get_field_options(project_key, issue_type_id, field_id), indent=2)


@mcp.tool()
def search_issues(jql: str, max_results: int = 50) -> str:
    """Search for issues using JQL (e.g. 'project = PROJ AND status = Open')"""
    return json.dumps(jira.search_issues(jql, max_results), indent=2)


if __name__ == "__main__":
    mcp.run()
