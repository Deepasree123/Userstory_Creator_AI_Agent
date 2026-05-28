

import os
import requests

# Load credentials from environment variables
JIRA_URL = os.environ.get('JIRA_URL', 'https://deepasree2395.atlassian.net/')
JIRA_USERNAME = os.environ.get('JIRA_USERNAME', 'deepasree2395@gmail.com')
JIRA_API_TOKEN = os.environ.get('JIRA_API_TOKEN', '')

# Fetch current user info for debugging (after variables are defined)
user_url = f"{JIRA_URL}/rest/api/2/myself"
user_response = requests.get(user_url, auth=(JIRA_USERNAME, JIRA_API_TOKEN), verify=False)
print("\n--- User Info ---")
if user_response.status_code == 200:
    try:
        print(user_response.json())
    except Exception as e:
        print(f"Error parsing user info: {e}")
        print(user_response.text)
else:
    print(f"Failed to fetch user info: {user_response.status_code} {user_response.text}")

import os
import requests

# Load credentials from environment variables
JIRA_URL = os.environ.get('JIRA_URL', 'https://deepasree2395.atlassian.net/')
JIRA_USERNAME = os.environ.get('JIRA_USERNAME', 'deepasree2395@gmail.com')
JIRA_API_TOKEN = os.environ.get('JIRA_API_TOKEN', '')

# Fetch all projects from JIRA
url = f"{JIRA_URL}/rest/api/2/project"
response = requests.get(url, auth=(JIRA_USERNAME, JIRA_API_TOKEN), verify=False)

if response.status_code == 200:
    try:
        projects = response.json()
        if isinstance(projects, list) and projects:
            print("Project keys and names:")
            for project in projects:
                print(f"Key: {project.get('key')}, Name: {project.get('name')}")
        else:
            print("No projects found or unexpected response format. Raw response:")
            print(projects)
    except Exception as e:
        print(f"Error parsing JSON response: {e}")
        print("Raw response text:")
        print(response.text)
else:
    print(f"Failed to fetch projects: {response.status_code} {response.text}")
