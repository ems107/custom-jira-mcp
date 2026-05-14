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
            **kwargs
        )
        response.raise_for_status()
        return response.json() if response.text else {}

    def get_issue(self, issue_key: str, expand: Optional[str] = None) -> Dict[str, Any]:
        """Get issue details including comments and custom fields"""
        params = {}
        if expand:
            params['expand'] = expand
        else:
            params['expand'] = 'changelog'

        return self._request('GET', f"/issue/{issue_key}", params=params)

    def get_issue_comments(self, issue_key: str) -> List[Dict[str, Any]]:
        """Get all comments for an issue"""
        issue = self.get_issue(issue_key)
        return issue.get('fields', {}).get('comment', {}).get('comments', [])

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
        return self._request('POST', f"/issue/{issue_key}/comments", json=data)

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
        return self._request('PUT', f"/issue/{issue_key}/comments/{comment_id}", json=data)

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

    def search_issues(self, jql: str, max_results: int = 50) -> List[Dict[str, Any]]:
        """Search for issues using JQL"""
        params = {
            'jql': jql,
            'maxResults': max_results,
            'expand': 'changelog'
        }
        result = self._request('GET', "/search", params=params)
        return result.get('issues', [])
