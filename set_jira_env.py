import os

# Set environment variables for MCP Atlassian
os.environ['JIRA_URL'] = "https://deepasree2395.atlassian.net/"
os.environ['JIRA_USERNAME'] = "deepasree2395@gmail.com"
# os.environ['JIRA_API_TOKEN'] = "<YOUR_JIRA_API_TOKEN>"  # Set this externally for security
os.environ['JIRA_Project_name'] = "HWDNJCJU-2"  # Hybrid Address
os.environ['TOOLSETS'] = "all"

print("JIRA environment variables set for MCP Atlassian.")
