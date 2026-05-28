import os
import requests

# Load credentials from environment variables
JIRA_URL = os.environ.get('JIRA_URL', 'https://deepasree2395.atlassian.net/')
JIRA_USERNAME = os.environ.get('JIRA_USERNAME', 'deepasree2395@gmail.com')
JIRA_API_TOKEN = os.environ.get('JIRA_API_TOKEN', '')
PROJECT_KEY = 'HT'  # Update if needed

# Fetch valid issue types for the project
url = f"{JIRA_URL}/rest/api/2/issue/createmeta?projectKeys={PROJECT_KEY}"
response = requests.get(url, auth=(JIRA_USERNAME, JIRA_API_TOKEN), verify=False)

if response.status_code == 200:
    try:
        data = response.json()
        print("Valid issue types for project:")
        for project in data.get('projects', []):
            for issue_type in project.get('issuetypes', []):
                print(f"Name: {issue_type.get('name')}, ID: {issue_type.get('id')}")
        print("\n--- Raw JSON response ---")
        print(data)
    except Exception as e:
        print(f"Error parsing JSON response: {e}")
        print("Raw response text:")
        print(response.text)
else:
    print(f"Failed to fetch issue types: {response.status_code} {response.text}")
