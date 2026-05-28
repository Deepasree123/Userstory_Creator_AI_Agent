from flask import Flask, request, jsonify
import requests

app = Flask(__name__)

# Configure your JIRA instance details
JIRA_URL = "https://your-domain.atlassian.net"
JIRA_USER = "your-email@example.com"
JIRA_API_TOKEN = "your-jira-api-token"

@app.route('/create-jira-story', methods=['POST'])
def create_jira_story():
    data = request.json
    summary = data.get('summary')
    description = data.get('description')
    project = data.get('project')
    issuetype = data.get('issuetype', 'Story')

    payload = {
        "fields": {
            "project": {"key": project},
            "summary": summary,
            "description": description,
            "issuetype": {"name": issuetype}
        }
    }
    auth = (JIRA_USER, JIRA_API_TOKEN)
    headers = {"Content-Type": "application/json"}
    response = requests.post(f"{JIRA_URL}/rest/api/2/issue", json=payload, auth=auth, headers=headers)
    if response.status_code == 201:
        return jsonify({"key": response.json()["key"], "status": "created"})
    else:
        return jsonify({"error": response.text, "status": "failed"}), 400

if __name__ == "__main__":
    app.run(port=5001, debug=True)
