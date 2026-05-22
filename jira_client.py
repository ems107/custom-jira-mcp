import re
import requests
from typing import Any, Dict, List, Optional
from requests.auth import HTTPBasicAuth

class JiraClient:
    def __init__(self, url: str, email: str, api_token: str):
        self.url = url.rstrip('/')
        self.email = email
        self.api_token = api_token
        self.auth = HTTPBasicAuth(email, api_token)
        self.headers = {'Accept': 'application/json', 'Content-Type': 'application/json'}

    def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        url = f"{self.url}/rest/api/3{endpoint}"
        response = requests.request(
            method,
            url,
            auth=self.auth,
            headers=self.headers,
            timeout=30,
            **kwargs
        )
        if not response.ok:
            raise Exception(f"{response.status_code} {response.reason}: {response.text}")
        return response.json() if response.text else {}

    def get_issue(self, issue_key: str, expand: Optional[str] = None) -> Dict[str, Any]:
        """Get issue details including comments and custom fields"""
        params = {}
        if expand:
            params['expand'] = expand

        result = self._request('GET', f"/issue/{issue_key}", params=params)
        return self._simplify_issue(result)

    def get_issue_comments(self, issue_key: str) -> List[Dict[str, Any]]:
        """Get all comments for an issue"""
        result = self._request('GET', f"/issue/{issue_key}/comment")
        comments = result.get('comments', [])
        for comment in comments:
            if comment.get('body'):
                comment['body'] = self._adf_to_markdown(comment['body'])
        return comments

    def _simplify_issue(self, issue: Dict[str, Any]) -> Dict[str, Any]:
        """Convert ADF fields to Markdown and strip noise from an issue response."""
        fields = issue.get('fields', {})
        if fields.get('description'):
            fields['description'] = self._adf_to_markdown(fields['description'])
        for comment in fields.get('comment', {}).get('comments', []):
            if comment.get('body'):
                comment['body'] = self._adf_to_markdown(comment['body'])
        issue['fields'] = self._clean(fields)
        return issue

    def _clean(self, obj: Any) -> Any:
        """Recursively strip noise: null customfields, self/avatarUrls, and user bloat."""
        if isinstance(obj, dict):
            if 'accountId' in obj:
                result = {'accountId': obj.get('accountId'), 'displayName': obj.get('displayName')}
                if obj.get('emailAddress'):
                    result['emailAddress'] = obj['emailAddress']
                return result
            return {
                k: self._clean(v)
                for k, v in obj.items()
                if k not in ('self', 'avatarUrls')
                and v is not None
            }
        if isinstance(obj, list):
            return [self._clean(i) for i in obj]
        return obj

    def add_comment(self, issue_key: str, comment_text: str) -> Dict[str, Any]:
        """Add a comment to an issue. Supports Markdown formatting."""
        return self._request('POST', f"/issue/{issue_key}/comment", json={'body': self._markdown_to_adf(comment_text)})

    def update_comment(self, issue_key: str, comment_id: str, comment_text: str) -> Dict[str, Any]:
        """Update an existing comment. Supports Markdown formatting."""
        return self._request('PUT', f"/issue/{issue_key}/comment/{comment_id}", json={'body': self._markdown_to_adf(comment_text)})

    def create_issue(self, project_key: str, issue_type: str, summary: str,
                     description: Optional[str] = None, fields: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create a new issue"""
        data = {
            'fields': {
                'project': {'key': project_key},
                'issuetype': {'name': issue_type},
                'summary': summary,
            }
        }

        if description:
            data['fields']['description'] = self._markdown_to_adf(description)

        if fields:
            data['fields'].update(fields)

        return self._request('POST', "/issue", json=data)

    def link_issues(self, issue_key: str, target_key: str, link_type: str = "relates to") -> Dict[str, Any]:
        """Link two issues together"""
        data = {
            'type': {'name': link_type},
            'inwardIssue': {'key': issue_key},
            'outwardIssue': {'key': target_key}
        }
        return self._request('POST', "/issueLink", json=data)

    def update_issue(self, issue_key: str, summary: str = None, description: str = None,
                     fields: Dict[str, Any] = None) -> Dict[str, Any]:
        """Update fields on an existing issue. Returns empty dict on success (Jira returns 204)."""
        data: Dict[str, Any] = {'fields': {}}

        if summary:
            data['fields']['summary'] = summary

        if description:
            data['fields']['description'] = self._markdown_to_adf(description)

        if fields:
            data['fields'].update(fields)

        return self._request('PUT', f"/issue/{issue_key}", json=data)

    def reply_to_comment(self, issue_key: str, comment_id: str, reply_text: str) -> Dict[str, Any]:
        """Add a comment that quotes an existing comment."""
        original = self._request('GET', f"/issue/{issue_key}/comment/{comment_id}")
        author = original.get('author', {}).get('displayName', 'Unknown')
        quoted_text = self._extract_adf_text(original.get('body', {}))

        data = {
            'body': {
                'version': 1,
                'type': 'doc',
                'content': [
                    {
                        'type': 'blockquote',
                        'content': [{'type': 'paragraph', 'content': [{'type': 'text', 'text': f"{author}: {quoted_text}"}]}]
                    },
                    *self._md_blocks(reply_text)
                ]
            }
        }
        return self._request('POST', f"/issue/{issue_key}/comment", json=data)

    def _markdown_to_adf(self, text: str) -> Dict[str, Any]:
        """Convert Markdown text to Atlassian Document Format (ADF)."""
        return {'version': 1, 'type': 'doc', 'content': self._md_blocks(text)}

    def _md_blocks(self, text: str) -> List[Dict[str, Any]]:
        """Parse Markdown into ADF block nodes."""
        blocks = []
        lines = text.split('\n')
        i = 0
        while i < len(lines):
            line = lines[i]
            if line.startswith('```'):
                lang = line[3:].strip()
                code_lines, i = [], i + 1
                while i < len(lines) and not lines[i].startswith('```'):
                    code_lines.append(lines[i])
                    i += 1
                blocks.append({'type': 'codeBlock', 'attrs': {'language': lang}, 'content': [{'type': 'text', 'text': '\n'.join(code_lines)}]})
            elif re.match(r'^#{1,6} ', line):
                level = len(line) - len(line.lstrip('#'))
                blocks.append({'type': 'heading', 'attrs': {'level': level}, 'content': self._md_inline(line[level:].strip())})
            elif re.match(r'^[-*] ', line):
                items = []
                while i < len(lines) and re.match(r'^[-*] ', lines[i]):
                    items.append({'type': 'listItem', 'content': [{'type': 'paragraph', 'content': self._md_inline(lines[i][2:])}]})
                    i += 1
                blocks.append({'type': 'bulletList', 'content': items})
                continue
            elif re.match(r'^\d+\. ', line):
                items = []
                while i < len(lines) and re.match(r'^\d+\. ', lines[i]):
                    items.append({'type': 'listItem', 'content': [{'type': 'paragraph', 'content': self._md_inline(re.sub(r'^\d+\. ', '', lines[i]))}]})
                    i += 1
                blocks.append({'type': 'orderedList', 'content': items})
                continue
            elif line.strip():
                para_lines = []
                while i < len(lines) and lines[i].strip() and not re.match(r'^#{1,6} |^[-*] |^\d+\. |^```', lines[i]):
                    para_lines.append(lines[i])
                    i += 1
                if para_lines:
                    blocks.append({'type': 'paragraph', 'content': self._md_inline('\n'.join(para_lines))})
                continue
            i += 1
        return blocks or [{'type': 'paragraph', 'content': [{'type': 'text', 'text': ''}]}]

    def _md_inline(self, text: str) -> List[Dict[str, Any]]:
        """Parse inline Markdown into ADF text nodes with marks."""
        nodes = []
        pattern = re.compile(r'\*\*(.+?)\*\*|\*(.+?)\*|_(.+?)_|`(.+?)`|\[(.+?)\]\((.+?)\)')
        last = 0
        for m in pattern.finditer(text):
            if m.start() > last:
                nodes.append({'type': 'text', 'text': text[last:m.start()]})
            g = m.groups()
            if g[0]:
                nodes.append({'type': 'text', 'text': g[0], 'marks': [{'type': 'strong'}]})
            elif g[1]:
                nodes.append({'type': 'text', 'text': g[1], 'marks': [{'type': 'em'}]})
            elif g[2]:
                nodes.append({'type': 'text', 'text': g[2], 'marks': [{'type': 'em'}]})
            elif g[3]:
                nodes.append({'type': 'text', 'text': g[3], 'marks': [{'type': 'code'}]})
            elif g[4]:
                nodes.append({'type': 'text', 'text': g[4], 'marks': [{'type': 'link', 'attrs': {'href': g[5]}}]})
            last = m.end()
        if last < len(text):
            nodes.append({'type': 'text', 'text': text[last:]})
        return nodes or [{'type': 'text', 'text': text}]

    def _adf_to_markdown(self, node: Dict[str, Any]) -> str:
        """Convert an ADF node tree to Markdown text, preserving formatting."""
        node_type = node.get('type', '')
        children = node.get('content', [])

        if node_type == 'text':
            text = node.get('text', '')
            for mark in node.get('marks', []):
                mt = mark.get('type', '')
                if mt == 'strong':
                    text = f'**{text}**'
                elif mt == 'em':
                    text = f'*{text}*'
                elif mt == 'code':
                    text = f'`{text}`'
                elif mt == 'link':
                    href = mark.get('attrs', {}).get('href', '')
                    text = f'[{text}]({href})'
                elif mt == 'strike':
                    text = f'~~{text}~~'
            return text

        if node_type == 'hardBreak':
            return '\n'

        if node_type in ('mention', 'emoji', 'inlineCard'):
            attrs = node.get('attrs', {})
            return attrs.get('text') or attrs.get('shortName') or attrs.get('url') or ''

        if node_type == 'paragraph':
            return ''.join(self._adf_to_markdown(c) for c in children)

        if node_type == 'heading':
            level = node.get('attrs', {}).get('level', 1)
            return f"{'#' * level} {''.join(self._adf_to_markdown(c) for c in children)}"

        if node_type == 'codeBlock':
            lang = (node.get('attrs') or {}).get('language') or ''
            code = ''.join(c.get('text', '') for c in children if c.get('type') == 'text')
            return f"```{lang}\n{code}\n```"

        if node_type == 'blockquote':
            inner = '\n\n'.join(self._adf_to_markdown(c) for c in children)
            return '\n'.join(f'> {line}' for line in inner.split('\n'))

        if node_type == 'bulletList':
            return '\n'.join(
                f"- {''.join(self._adf_to_markdown(c) for c in item.get('content', []))}"
                for item in children
            )

        if node_type == 'orderedList':
            return '\n'.join(
                f"{i}. {''.join(self._adf_to_markdown(c) for c in item.get('content', []))}"
                for i, item in enumerate(children, 1)
            )

        if node_type == 'rule':
            return '---'

        if node_type == 'doc':
            return '\n\n'.join(p for p in (self._adf_to_markdown(c) for c in children) if p)

        return ''.join(self._adf_to_markdown(c) for c in children)

    def _extract_adf_text(self, node: Dict[str, Any]) -> str:
        """Recursively extract plain text from an ADF node (used only for blockquote sources)."""
        if node.get('type') == 'text':
            return node.get('text', '')
        return ' '.join(
            part for child in node.get('content', [])
            if (part := self._extract_adf_text(child))
        )

    def get_create_meta(self, project_key: str) -> List[Dict[str, Any]]:
        """Get available issue types for a project"""
        result = self._request('GET', f"/issue/createmeta/{project_key}/issuetypes")
        return self._clean(result.get('issueTypes', []))

    def get_issue_type_fields(self, project_key: str, issue_type_id: str) -> List[Dict[str, Any]]:
        """Get fields for a specific issue type, truncating allowedValues on optional fields"""
        result = self._request('GET', f"/issue/createmeta/{project_key}/issuetypes/{issue_type_id}")
        return self._clean_fields(result.get('fields', []))

    def get_field_options(self, project_key: str, issue_type_id: str, field_id: str) -> List[Dict[str, Any]]:
        """Get all allowed values for a specific field"""
        result = self._request('GET', f"/issue/createmeta/{project_key}/issuetypes/{issue_type_id}")
        for field in result.get('fields', []):
            if field.get('fieldId') == field_id:
                return [
                    {k: v for k, v in av.items() if k in ('id', 'name', 'value') and v}
                    for av in field.get('allowedValues', [])
                ]
        return []

    def _clean_fields(self, fields: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Keep only essential field metadata; truncate allowedValues on optional fields >20 options."""
        result = []
        for field in fields:
            allowed = [
                {k: v for k, v in av.items() if k in ('id', 'name', 'value') and v}
                for av in field.get('allowedValues', [])
            ]
            cleaned: Dict[str, Any] = {
                'fieldId': field.get('fieldId'),
                'name': field.get('name'),
                'required': field.get('required', False),
                'schema': field.get('schema'),
            }
            if allowed:
                if not cleaned['required'] and len(allowed) > 20:
                    cleaned['allowedValues'] = allowed[:20]
                    cleaned['_truncated'] = True
                else:
                    cleaned['allowedValues'] = allowed
            result.append(cleaned)
        return result

    def search_issues(self, jql: str, max_results: int = 50) -> List[Dict[str, Any]]:
        """Search for issues using JQL"""
        data = {
            'jql': jql,
            'maxResults': max_results,
            'fields': ['key', 'summary', 'status', 'issuetype', 'priority', 'assignee'],
        }
        result = self._request('POST', "/search/jql", json=data)
        return [self._clean(i) for i in result.get('issues', [])]
