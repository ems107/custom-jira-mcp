#!/usr/bin/env python3
import json
import sys
from flask import Flask, request, jsonify
from jira_client import JiraClient
from config import get_jira_config, get_server_config

app = Flask(__name__)
jira_client = None

def initialize_jira():
    global jira_client
    try:
        jira_config = get_jira_config()
        jira_client = JiraClient(
            url=jira_config['url'],
            email=jira_config['email'],
            api_token=jira_config['api_token']
        )
    except Exception as e:
        print(f"Error initializing Jira client: {e}", file=sys.stderr)
        sys.exit(1)

@app.before_request
def before_request():
    if request.method == 'OPTIONS':
        return '', 204

@app.route('/mcp', methods=['POST'])
def handle_mcp():
    """Handle MCP protocol requests"""
    try:
        data = request.get_json()
        method = data.get('method')
        params = data.get('params', {})

        if method == 'initialize':
            return jsonify({
                'protocolVersion': '2024-11-05',
                'capabilities': {
                    'tools': {
                        'listChanged': False
                    }
                },
                'serverInfo': {
                    'name': 'Jira MCP',
                    'version': '1.0.0'
                }
            })

        elif method == 'tools/list':
            return jsonify({
                'tools': [
                    {
                        'name': 'get_issue',
                        'description': 'Get an issue with all details including comments and custom fields',
                        'inputSchema': {
                            'type': 'object',
                            'properties': {
                                'issue_key': {
                                    'type': 'string',
                                    'description': 'The issue key (e.g., PROJ-123)'
                                }
                            },
                            'required': ['issue_key']
                        }
                    },
                    {
                        'name': 'get_issue_comments',
                        'description': 'Get all comments for an issue',
                        'inputSchema': {
                            'type': 'object',
                            'properties': {
                                'issue_key': {
                                    'type': 'string',
                                    'description': 'The issue key (e.g., PROJ-123)'
                                }
                            },
                            'required': ['issue_key']
                        }
                    },
                    {
                        'name': 'add_comment',
                        'description': 'Add a comment to an issue',
                        'inputSchema': {
                            'type': 'object',
                            'properties': {
                                'issue_key': {
                                    'type': 'string',
                                    'description': 'The issue key (e.g., PROJ-123)'
                                },
                                'comment': {
                                    'type': 'string',
                                    'description': 'The comment text'
                                }
                            },
                            'required': ['issue_key', 'comment']
                        }
                    },
                    {
                        'name': 'update_comment',
                        'description': 'Update an existing comment on an issue',
                        'inputSchema': {
                            'type': 'object',
                            'properties': {
                                'issue_key': {
                                    'type': 'string',
                                    'description': 'The issue key (e.g., PROJ-123)'
                                },
                                'comment_id': {
                                    'type': 'string',
                                    'description': 'The comment ID to update'
                                },
                                'comment': {
                                    'type': 'string',
                                    'description': 'The updated comment text'
                                }
                            },
                            'required': ['issue_key', 'comment_id', 'comment']
                        }
                    },
                    {
                        'name': 'create_issue',
                        'description': 'Create a new issue',
                        'inputSchema': {
                            'type': 'object',
                            'properties': {
                                'project_key': {
                                    'type': 'string',
                                    'description': 'Project key (e.g., PROJ)'
                                },
                                'issue_type': {
                                    'type': 'string',
                                    'description': 'Issue type (e.g., Bug, Task, Story)'
                                },
                                'summary': {
                                    'type': 'string',
                                    'description': 'Issue summary/title'
                                },
                                'description': {
                                    'type': 'string',
                                    'description': 'Issue description (optional)'
                                },
                                'fields': {
                                    'type': 'object',
                                    'description': 'Additional custom fields as JSON (optional)'
                                }
                            },
                            'required': ['project_key', 'issue_type', 'summary']
                        }
                    },
                    {
                        'name': 'link_issues',
                        'description': 'Link two issues together',
                        'inputSchema': {
                            'type': 'object',
                            'properties': {
                                'issue_key': {
                                    'type': 'string',
                                    'description': 'First issue key (e.g., PROJ-123)'
                                },
                                'target_key': {
                                    'type': 'string',
                                    'description': 'Second issue key (e.g., PROJ-456)'
                                },
                                'link_type': {
                                    'type': 'string',
                                    'description': 'Link type (e.g., "relates to", "is blocked by", "blocks")',
                                    'default': 'relates to'
                                }
                            },
                            'required': ['issue_key', 'target_key']
                        }
                    },
                    {
                        'name': 'search_issues',
                        'description': 'Search for issues using JQL',
                        'inputSchema': {
                            'type': 'object',
                            'properties': {
                                'jql': {
                                    'type': 'string',
                                    'description': 'JQL query (e.g., "project = PROJ AND status = Open")'
                                },
                                'max_results': {
                                    'type': 'integer',
                                    'description': 'Maximum results to return',
                                    'default': 50
                                }
                            },
                            'required': ['jql']
                        }
                    }
                ]
            })

        elif method == 'tools/call':
            tool_name = params.get('name')
            tool_args = params.get('arguments', {})

            result = handle_tool_call(tool_name, tool_args)
            return jsonify({'content': [{'type': 'text', 'text': json.dumps(result, indent=2)}]})

        else:
            return jsonify({'error': f'Unknown method: {method}'}), 400

    except Exception as e:
        return jsonify({'error': str(e)}), 500

def handle_tool_call(tool_name: str, args: dict) -> dict:
    """Execute a tool call"""
    try:
        if tool_name == 'get_issue':
            return jira_client.get_issue(args['issue_key'])

        elif tool_name == 'get_issue_comments':
            return {'comments': jira_client.get_issue_comments(args['issue_key'])}

        elif tool_name == 'add_comment':
            return jira_client.add_comment(args['issue_key'], args['comment'])

        elif tool_name == 'update_comment':
            return jira_client.update_comment(
                args['issue_key'],
                args['comment_id'],
                args['comment']
            )

        elif tool_name == 'create_issue':
            return jira_client.create_issue(
                args['project_key'],
                args['issue_type'],
                args['summary'],
                description=args.get('description'),
                fields=args.get('fields')
            )

        elif tool_name == 'link_issues':
            return jira_client.link_issues(
                args['issue_key'],
                args['target_key'],
                link_type=args.get('link_type', 'relates to')
            )

        elif tool_name == 'search_issues':
            return {
                'issues': jira_client.search_issues(
                    args['jql'],
                    max_results=args.get('max_results', 50)
                )
            }

        else:
            return {'error': f'Unknown tool: {tool_name}'}

    except Exception as e:
        return {'error': str(e)}

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({'status': 'ok', 'service': 'Jira MCP'})

if __name__ == '__main__':
    initialize_jira()
    server_config = get_server_config()
    print(f"Starting Jira MCP server on {server_config['host']}:{server_config['port']}")
    app.run(host=server_config['host'], port=server_config['port'], debug=False)
