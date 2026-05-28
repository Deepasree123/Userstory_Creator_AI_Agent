import os
import requests
import json
import re
import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class APIError(Exception):
    """Custom exception for API-related errors."""
    def __init__(self, message, suggestion=None, status_code=None):
        self.message = message
        self.suggestion = suggestion
        self.status_code = status_code
        super().__init__(self.message)
    
    def __str__(self):
        msg = f"API Error: {self.message}"
        if self.suggestion:
            msg += f"\n💡 Suggestion: {self.suggestion}"
        return msg

class OpenAIClient:
    def __init__(self, api_key, endpoint):
        self.api_key = api_key
        self.endpoint = endpoint
        self.max_retries = 3
        self.base_wait_time = 1  # seconds
    
    def _retry_with_backoff(self, func, *args, **kwargs):
        """
        Executes a function with exponential backoff retry logic.
        Returns: function result or raises APIError
        """
        last_exception = None
        
        for attempt in range(self.max_retries):
            try:
                return func(*args, **kwargs)
            except requests.exceptions.Timeout as e:
                last_exception = APIError(
                    f"Request timeout (attempt {attempt + 1}/{self.max_retries})",
                    suggestion="The API server is taking too long to respond. Try again in a moment.",
                    status_code=None
                )
                logger.warning(f"Timeout on attempt {attempt + 1}: {e}")
            except requests.exceptions.ConnectionError as e:
                last_exception = APIError(
                    f"Connection failed (attempt {attempt + 1}/{self.max_retries})",
                    suggestion="Check your internet connection and ensure the API endpoint is accessible.",
                    status_code=None
                )
                logger.warning(f"Connection error on attempt {attempt + 1}: {e}")
            except requests.exceptions.HTTPError as e:
                status_code = e.response.status_code if hasattr(e, 'response') else None
                
                if status_code == 401:
                    raise APIError(
                        "Authentication failed (401 Unauthorized)",
                        suggestion="Your API key is invalid or expired. Please check your credentials.",
                        status_code=401
                    )
                elif status_code == 429:
                    wait_time = self.base_wait_time * (2 ** attempt)
                    last_exception = APIError(
                        f"Rate limit exceeded (attempt {attempt + 1}/{self.max_retries})",
                        suggestion=f"API rate limit reached. Waiting {wait_time} seconds before retry.",
                        status_code=429
                    )
                    logger.warning(f"Rate limit hit, waiting {wait_time}s before retry...")
                    time.sleep(wait_time)
                    continue
                elif status_code == 500:
                    last_exception = APIError(
                        f"API server error (attempt {attempt + 1}/{self.max_retries})",
                        suggestion="The API server is experiencing issues. Please try again shortly.",
                        status_code=500
                    )
                    logger.warning(f"Server error on attempt {attempt + 1}")
                else:
                    raise APIError(
                        f"HTTP error {status_code}: {str(e)}",
                        suggestion="An unexpected HTTP error occurred. Check the API status.",
                        status_code=status_code
                    )
            except Exception as e:
                raise APIError(
                    str(e),
                    suggestion="An unexpected error occurred. Check your inputs and try again.",
                    status_code=None
                )
            
            # Exponential backoff: wait 1s, 2s, 4s, etc.
            if attempt < self.max_retries - 1:
                wait_time = self.base_wait_time * (2 ** attempt)
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
        
        # All retries exhausted
        if last_exception:
            raise last_exception
        raise APIError(
            "All retry attempts failed",
            suggestion="Please try again later or contact support.",
            status_code=None
        )

    
    def generate_test_cases(self, user_story_text):
        def _make_request(prompt_text):
            headers = {
                "api-key": self.api_key,
                "Content-Type": "application/json"
            }
            data = {
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are an expert QA test case writer. "
                            "Always return only valid JSON as requested."
                        )
                    },
                    {"role": "user", "content": prompt_text}
                ],
                "temperature": 0.2,
                "max_tokens": 5000
            }
            
            response = requests.post(self.endpoint, headers=headers, json=data, verify=False, timeout=120)
            response.raise_for_status()
            return response

        def _extract_json_payload(content):
            if not isinstance(content, str):
                return content

            cleaned = content.strip()

            # Handle fenced markdown responses.
            fenced_match = re.search(r"```(?:json)?\s*(.*?)\s*```", cleaned, re.DOTALL | re.IGNORECASE)
            if fenced_match:
                cleaned = fenced_match.group(1).strip()

            # First attempt: parse the full payload.
            try:
                parsed = json.loads(cleaned)
                return parsed
            except Exception:
                pass

            # Fallback: locate a JSON array in free-form text.
            array_match = re.search(r"\[.*\]", cleaned, re.DOTALL)
            if array_match:
                try:
                    return json.loads(array_match.group(0))
                except Exception:
                    return cleaned

            return cleaned

        def _extract_rows_and_status(payload):
            is_complete = False

            if isinstance(payload, list):
                return payload, is_complete, payload

            if isinstance(payload, dict):
                if isinstance(payload.get("is_complete"), bool):
                    is_complete = payload["is_complete"]
                elif isinstance(payload.get("complete"), bool):
                    is_complete = payload["complete"]

                if isinstance(payload.get("test_cases"), list):
                    return payload["test_cases"], is_complete, payload
                if isinstance(payload.get("data"), list):
                    return payload["data"], is_complete, payload

                return None, is_complete, payload

            return None, is_complete, payload

        def _row_key(row):
            return (
                str(row.get("User Story #", "")).strip().lower(),
                str(row.get("Test Case #", "")).strip().lower(),
                str(row.get("Test Case Name", "")).strip().lower(),
                str(row.get("Step #", "")).strip().lower(),
                str(row.get("Test Steps", "")).strip().lower(),
                str(row.get("Expected Result", "")).strip().lower()
            )

        def _existing_case_refs(rows, limit=200):
            refs = []
            seen = set()
            for row in rows:
                tc_num = str(row.get("Test Case #", "")).strip()
                tc_name = str(row.get("Test Case Name", "")).strip()
                ref = f"{tc_num} | {tc_name}".strip(" |")
                if ref and ref not in seen:
                    seen.add(ref)
                    refs.append(ref)
                if len(refs) >= limit:
                    break
            return refs

        try:
            all_rows = []
            seen_keys = set()
            stalled_rounds = 0
            max_rounds = 6

            for round_no in range(1, max_rounds + 1):
                existing_refs = _existing_case_refs(all_rows)
                existing_section = ""
                if existing_refs:
                    existing_section = (
                        "Already generated test cases. Do not repeat these test cases; only add missing coverage:\n"
                        + "\n".join(f"- {ref}" for ref in existing_refs)
                        + "\n"
                    )

                prompt = (
                    "Generate comprehensive manual test cases for the following user story. "
                    "For this user story, generate MULTIPLE distinct test cases, not just one. Each test case should cover a different scenario, rule, business logic, exception, validation, or user path. "
                    "Do NOT combine all requirements into a single test case. Instead, split the user story into as many test cases as needed to cover all meaningful behaviors, including positive, negative, alternate, boundary, error, and permission scenarios, and cross-page journeys when the flow spans multiple pages. "
                    "Create exhaustive coverage across happy path, alternate path, negative, boundary, validation, error handling, permission, session, and data integrity scenarios where relevant. "
                    "For each test case, generate a detailed sequence of step-by-step actions with a separate JSON object for every step. "
                    "Each non-trivial test case should usually contain at least 8 detailed steps and can exceed 20 when needed. "
                    "Do not collapse the procedure into a single step. "
                    "Make each 'Test Steps' value specific and each 'Expected Result' specific to that exact step. "
                    "Reuse the same 'Test Case #' across rows belonging to the same test case, and increment only 'Step #' within that case. "
                    "Return ONLY valid JSON in this exact object format: "
                    "{\"test_cases\": [ ... ], \"is_complete\": true|false}. "
                    "Set 'is_complete' to true only when no additional meaningful test cases remain. "
                    "Each object inside 'test_cases' must use exactly these keys: "
                    "'User Story #', 'Test Case #', 'Test Case Name', 'Test Description', 'Severity', 'Step #', 'Test Steps', 'Expected Result'. "
                    "The 'Severity' field must be one of High, Medium, Low. "
                    "The 'User Story #' field should be formatted as US_001 style. "
                    f"This is continuation round {round_no}. "
                    + existing_section +
                    "User Story:\n" + user_story_text
                )

                response = self._retry_with_backoff(_make_request, prompt)
                result = response.json()

                if not ("choices" in result and result["choices"] and "message" in result["choices"][0]):
                    if all_rows:
                        break
                    return str(result)

                content = result["choices"][0]["message"].get("content", "No content returned.")
                payload = _extract_json_payload(content)
                rows, is_complete, raw_payload = _extract_rows_and_status(payload)

                if rows is None:
                    if all_rows:
                        break
                    return raw_payload

                new_count = 0
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    key = _row_key(row)
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    all_rows.append(row)
                    new_count += 1

                if new_count == 0:
                    stalled_rounds += 1
                else:
                    stalled_rounds = 0

                if is_complete:
                    break

                if stalled_rounds >= 2:
                    break

            return all_rows
        except requests.exceptions.ValueError as ve:
            raise APIError(
                f"Invalid JSON response from API",
                suggestion="The API returned non-JSON data. This might be a temporary issue. Please try again.",
                status_code=None
            )
        except APIError:
            raise
        except Exception as e:
            raise APIError(
                f"Unexpected error during test case generation: {str(e)}",
                suggestion="Check your inputs and API configuration, then try again.",
                status_code=None
            )

    
    def generate_user_stories(self, requirement_text):
        def _make_request():
            headers = {
                "api-key": self.api_key,
                "Content-Type": "application/json"
            }
            user_story_format = '''\nTitle:\n------\n\nUser Story:\n-----------\nAs a <user role>,\nI want <goal/functionality>,\nSo that <business value>.\n\nDescription / Context:\n----------------------\n<Add details>\n\nAcceptance Criteria:\n--------------------\nScenario 1:\nGiven ...\nWhen ...\nThen ...\n\nScenario 2:\nGiven ...\nWhen ...\nThen ...\n\nIn-Scope:\n---------\n\nOut-of-Scope:\n-------------\n\nDependencies:\n-------------\n\nAssumptions:\n------------\n\nConstraints:\n-----------\n\nPriority:\n---------\n\nStory Points:\n-------------\n'''
            prompt = (
                "Split the following requirements into as many individual user stories as needed for full coverage. "
                "Generate exhaustive coverage so no requirement detail is missed or leaked. "
                "For each requirement, sub-feature, business rule, exception path, validation rule, and role-based variation, generate separate user stories where needed. "
                "Do not combine unrelated requirements into a single user story. "
                "Do not cap the number of user stories. Continue until all requirement content is fully represented. "
                "Before finalizing, self-check that every meaningful requirement statement maps to at least one generated story. "
                "Output each user story separately, each starting with the Title section.\n\n"
                f"Requirements:\n{requirement_text}\n\nFormat:\n{user_story_format}"
            )
            data = {
                "messages": [
                    {"role": "system", "content": "You are an expert in writing user stories."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.2,
                "max_tokens": 12000
            }
            response = requests.post(self.endpoint, headers=headers, json=data, verify=False, timeout=90)
            response.raise_for_status()
            return response
        
        try:
            response = self._retry_with_backoff(_make_request)
            return response.json()["choices"][0]["message"]["content"]
        except APIError:
            raise
        except Exception as e:
            raise APIError(
                f"Unexpected error during user story generation: {str(e)}",
                suggestion="Check your inputs and API configuration, then try again.",
                status_code=None
            )

    def generate_epics_and_user_stories(self, requirement_text):
        def _make_request():
            headers = {
                "api-key": self.api_key,
                "Content-Type": "application/json"
            }
            user_story_format = '''\nTitle:\n------\n\nUser Story:\n-----------\nAs a <user role>,\nI want <goal/functionality>,\nSo that <business value>.\n\nDescription / Context:\n----------------------\n<Add details>\n\nAcceptance Criteria:\n--------------------\nScenario 1:\nGiven ...\nWhen ...\nThen ...\n\nScenario 2:\nGiven ...\nWhen ...\nThen ...\n\nIn-Scope:\n---------\n\nOut-of-Scope:\n-------------\n\nDependencies:\n-------------\n\nAssumptions:\n------------\n\nConstraints:\n-----------\n\nPriority:\n---------\n\nStory Points:\n-------------\n'''
            prompt = (
                "Create a structured backlog from the requirement. "
                "First create one or more Epics, and under each Epic create the relevant User Stories. "
                "Ensure exhaustive coverage so no requirement detail is missed or leaked. "
                "Generate as many epics and stories as needed; do not cap output size at a fixed count. "
                "Split distinct requirements, business rules, role variations, validation conditions, and exception flows into separate user stories where appropriate. "
                "Output plain text only in this exact structure: "
                "Start each epic with 'Epic: <name>' followed by 'Epic Description: <description>'. "
                "Then list all user stories under that epic, and each user story must start with 'Title:' and follow the exact user story format provided. "
                "Do not return markdown code blocks.\n\n"
                f"Requirement:\n{requirement_text}\n\n"
                f"User Story Format:\n{user_story_format}"
            )
            data = {
                "messages": [
                    {"role": "system", "content": "You are an expert product owner and business analyst."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.2,
                "max_tokens": 12000
            }
            response = requests.post(self.endpoint, headers=headers, json=data, verify=False, timeout=90)
            response.raise_for_status()
            return response

        try:
            response = self._retry_with_backoff(_make_request)
            return response.json()["choices"][0]["message"]["content"]
        except APIError:
            raise
        except Exception as e:
            raise APIError(
                f"Unexpected error during epic and user story generation: {str(e)}",
                suggestion="Check your inputs and API configuration, then try again.",
                status_code=None
            )

# Usage example:
# client = OpenAIClient(api_key="YOUR_API_KEY", endpoint="YOUR_ENDPOINT")
# user_stories = client.generate_user_stories(requirement_text)
