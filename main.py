from document_parser import DocumentParser
from openai_client import OpenAIClient
import os

INPUT_DIR = "input"
API_KEY = "3321acf5-6395-4218-a075-a205fe92c23e"
ENDPOINT = "https://aicafe.hcl.com/AICafeService/api/v1/subscription/openai/deployments/gpt-4.1/chat/completions?api-version=2024-12-01-preview"

parser = DocumentParser(INPUT_DIR)
documents = parser.parse_all()

client = OpenAIClient(API_KEY, ENDPOINT)

user_stories = {}
for filename, requirement_text in documents.items():
    try:
        stories = client.generate_user_stories(requirement_text)
        user_stories[filename] = stories
    except Exception as e:
        user_stories[filename] = f"Error: {e}"

# Output user stories to TXT files
output_dir = "output"
os.makedirs(output_dir, exist_ok=True)
for filename, stories in user_stories.items():
    out_file = os.path.join(output_dir, f"{filename}_user_stories.txt")
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(stories)

print("User stories generated and saved in the output folder.")
