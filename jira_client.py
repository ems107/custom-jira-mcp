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
                comment['body'] = self._extract_adf_text(comment['body'])
        return comments

    def _simplify_issue(self, issue: Dict[str, Any]) -> Dict[str, Any]:
        """Convert ADF fields to plain text and strip noise from an issue response."""
        fields = issue.get('fields', {})
        if fields.get('description'):
            fields['description'] = self._extract_adf_text(fields['description'])
        for comment in fields.get('comment', {}).get('comments', []):
            if comment.get('body'):
                comment['body'] = self._extract_adf_text(comment['body'])
        issue['fields'] = self._clean(fields)
        return issue

    def _clean(self, obj: Any) -> Any:
        """Recursively strip noise: null customfields, self/avatarUrls, and user bloat."""
        if isinstance(obj, dict):
            if 'accountId' in obj:
                return obj.get('displayName')
            return {
                k: self._clean(v)
                for k, v in obj.items()
                if not (k.startswith('customfield_') and v is None)
                and k not in ('self', 'avatarUrls')
                and v is not None
            }
        if isinstance(obj, list):
            return [self._clean(i) for i in obj]
        return obj

    def add_comment(self, issue_key: str, comment_text: str) -> Dict[str, Any]:
        """Add a comment to an issue"""
        data = {
            'body': {
                'version': 1,
                'type': 'doc',
                'content': [
                    {
                        'type': 'paragraph',
                        'content': [
                            {
                                'type': 'text',
                                'text': comment_text
                            }
                        ]
                    }
                ]
            }
        }
        return self._request('POST', f"/issue/{issue_key}/comment", json=data)

    def update_comment(self, issue_key: str, comment_id: str, comment_text: str) -> Dict[str, Any]:
        """Update an existing comment"""
        data = {
            'body': {
                'version': 1,
                'type': 'doc',
                'content': [
                    {
                        'type': 'paragraph',
                        'content': [
                            {
                                'type': 'text',
                                'text': comment_text
                            }
                        ]
                    }
                ]
            }
        }
        return self._request('PUT', f"/issue/{issue_key}/comment/{comment_id}", json=data)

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
            data['fields']['description'] = {
                'version': 1,
                'type': 'doc',
                'content': [
                    {
                        'type': 'paragraph',
                        'content': [
                            {
                                'type': 'text',
                                'text': description
                            }
                        ]
                    }
                ]
            }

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
            data['fields']['description'] = {
                'version': 1,
                'type': 'doc',
                'content': [
                    {
                        'type': 'paragraph',
                        'content': [{'type': 'text', 'text': description}]
                    }
                ]
            }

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
                        'content': [
                            {
                                'type': 'paragraph',
                                'content': [{'type': 'text', 'text': f"{author}: {quoted_text}"}]
                            }
                        ]
                    },
                    {
                        'type': 'paragraph',
                        'content': [{'type': 'text', 'text': reply_text}]
                    }
                ]
            }
        }
        return self._request('POST', f"/issue/{issue_key}/comment", json=data)

    def _extract_adf_text(self, node: Dict[str, Any]) -> str:
        """Recursively extract plain text from an ADF node."""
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
