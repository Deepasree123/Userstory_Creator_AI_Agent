


# --- All imports at the top ---
import os
import re
import json
from flask import Flask, request, render_template, send_from_directory, session, jsonify, send_file
from openai_client import OpenAIClient, APIError
from document_parser import DocumentParser
from validators import StoryValidator, DuplicateDetector
from export_utils import ExportUtils

# --- App instance ---
app = Flask(__name__)
app.secret_key = 'dev_secret_123'

# --- Constants ---
API_KEY = "06e19064-66a5-4f12-b79b-8a103a6220ce"
ENDPOINT = "https://aicafe.hcl.com/AICafeService/api/v1/subscription/openai/deployments/gpt-4.1/chat/completions?api-version=2024-12-01-preview"
UPLOAD_FOLDER = 'input'
OUTPUT_FOLDER = 'output'

# --- Generate Test Cases Route ---
@app.route('/generate_test_cases', methods=['POST'])
def generate_test_cases():
    import json
    import re

    def _normalize_test_cases(raw_value):
        if isinstance(raw_value, list):
            return raw_value, None

        if not isinstance(raw_value, str):
            return None, str(raw_value)

        text = raw_value.strip()

        fenced_match = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
        if fenced_match:
            text = fenced_match.group(1).strip()

        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return parsed, None
            if isinstance(parsed, dict) and isinstance(parsed.get('test_cases'), list):
                return parsed['test_cases'], None
        except Exception:
            pass

        # Recover complete JSON objects from truncated array output.
        object_strings = re.findall(r'\{[^{}]*\}', text, re.DOTALL)
        recovered = []
        for obj_str in object_strings:
            try:
                parsed_obj = json.loads(obj_str)
                if isinstance(parsed_obj, dict):
                    recovered.append(parsed_obj)
            except Exception:
                continue
        if recovered:
            return recovered, None

        return None, raw_value

    story_text = request.form.get('story_text')
    if not story_text:
        return jsonify({'error': 'No user story provided'}), 400
    try:
        client = OpenAIClient(API_KEY, ENDPOINT)
        test_cases = client.generate_test_cases(story_text)

        normalized, raw_text = _normalize_test_cases(test_cases)
        if normalized is None:
            return jsonify({
                'error': 'Could not parse test cases from model response. Please try again.',
                'raw': raw_text
            }), 200

        return jsonify({'test_cases': normalized})
    except APIError as e:
        return jsonify({
            'error': str(e.message),
            'suggestion': e.suggestion
        }), 500
    except Exception as e:
        return jsonify({'error': f'Unexpected error: {str(e)}', 'suggestion': 'Please try again or contact support.'}), 500

# --- Duplicate Detection Route ---
@app.route('/detect_duplicates', methods=['POST'])
def detect_duplicates():
    """Detects duplicate requirements before processing."""
    requirement_text = request.form.get('requirement_text')
    if not requirement_text:
        return jsonify({'error': 'No requirement text provided'}), 400
    
    try:
        result = DuplicateDetector.detect_requirement_duplicates(requirement_text, threshold=0.75)
        return jsonify(result), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# --- INVEST Validation Route ---
@app.route('/validate_invest', methods=['POST'])
def validate_invest():
    """Validates user stories against INVEST criteria."""
    story_text = request.form.get('story_text')
    if not story_text:
        return jsonify({'error': 'No user story provided'}), 400
    
    try:
        results = StoryValidator.validate_invest_criteria(story_text)
        return jsonify(results), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# --- Story Points Estimation Route ---
@app.route('/estimate_story_points', methods=['POST'])
def estimate_story_points():
    """Estimates story points for a user story."""
    story_text = request.form.get('story_text')
    if not story_text:
        return jsonify({'error': 'No user story provided'}), 400
    
    try:
        result = StoryValidator.estimate_story_points(story_text)
        return jsonify(result), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# --- Export Routes ---
@app.route('/export_stories', methods=['POST'])
def export_stories():
    """Exports user stories in requested format (CSV, JSON, or PDF)."""
    export_format = request.form.get('format', 'csv').lower()
    stories = session.get('user_stories', [])

    # Session may have overflowed (>4KB); fall back to reading from the output file on disk
    if not stories:
        filename = request.form.get('filename') or session.get('filename')
        if filename:
            output_path = os.path.join(OUTPUT_FOLDER, f"{filename}_user_stories.txt")
            if os.path.exists(output_path):
                with open(output_path, 'r', encoding='utf-8') as f:
                    raw = f.read()
                # Use the same splitting logic as generation to ensure each story is complete
                def split_user_stories(stories_text):
                    import re
                    split_stories = re.split(r'(?=^Title:)', stories_text, flags=re.MULTILINE)
                    return [s.strip() for s in split_stories if s.strip()]
                stories = split_user_stories(raw)

    if not stories:
        return jsonify({'error': 'No user stories to export. Please regenerate your stories and try again.'}), 400
    
    try:
        if export_format == 'csv':
            csv_content = ExportUtils.stories_to_csv(stories)
            from io import BytesIO
            return send_file(
                BytesIO(csv_content.encode('utf-8')),
                mimetype='text/csv',
                as_attachment=True,
                download_name='user_stories.csv'
            )
        elif export_format == 'json':
            json_content = ExportUtils.stories_to_json(stories)
            from io import BytesIO
            return send_file(
                BytesIO(json_content.encode('utf-8')),
                mimetype='application/json',
                as_attachment=True,
                download_name='user_stories.json'
            )
        elif export_format == 'pdf':
            try:
                pdf_content = ExportUtils.generate_pdf_content(stories)
                from io import BytesIO
                return send_file(
                    BytesIO(pdf_content),
                    mimetype='application/pdf',
                    as_attachment=True,
                    download_name='user_stories.pdf'
                )
            except ImportError:
                return jsonify({
                    'error': 'PDF export is not available',
                    'suggestion': 'Install reportlab using: pip install reportlab'
                }), 400
        else:
            return jsonify({'error': f'Unsupported export format: {export_format}'}), 400
    except Exception as e:
        return jsonify({'error': f'Export failed: {str(e)}'}), 500

@app.route('/export_test_cases', methods=['POST'])
def export_test_cases():
    """Exports test cases in requested format (CSV or Excel)."""
    export_format = request.form.get('format', 'csv').lower()
    test_cases_json = request.form.get('test_cases')
    
    if not test_cases_json:
        return jsonify({'error': 'No test cases to export'}), 400
    
    try:
        test_cases = json.loads(test_cases_json)
        
        if export_format == 'csv':
            csv_content = ExportUtils.test_cases_to_csv(test_cases)
            from io import BytesIO
            return send_file(
                BytesIO(csv_content.encode('utf-8')),
                mimetype='text/csv',
                as_attachment=True,
                download_name='test_cases.csv'
            )
        else:
            return jsonify({'error': f'Unsupported format: {export_format}'}), 400
    except Exception as e:
        return jsonify({'error': f'Export failed: {str(e)}'}), 500

# --- Routes ---
@app.route('/save_story', methods=['POST'])
def save_story():
    idx = int(request.form.get('story_index'))
    new_text = request.form.get('story_text')
    user_stories = session.pop('user_stories', [])
    if user_stories and 0 <= idx < len(user_stories):
        user_stories[idx] = new_text
        session['user_stories'] = user_stories
        return {'success': True}
    return {'success': False, 'error': 'Invalid index'}, 400

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        generation_mode = request.form.get('generation_mode', 'stories')
        text = request.form.get('requirement_text')
        files = request.files.getlist('requirement_file')  # Support multiple files
        filenames = []
        all_requirement_text = ""

        def split_user_stories(stories_text):
            split_stories = re.split(r'(?=^Title:)', stories_text, flags=re.MULTILINE)
            return [s.strip() for s in split_stories if s.strip()]

        def parse_epics_and_stories(epic_story_text):
            epics = []
            seen_titles = {}
            epic_blocks = re.split(r'(?=^Epic:)', epic_story_text, flags=re.MULTILINE)
            epic_blocks = [b.strip() for b in epic_blocks if b.strip()]

            for block in epic_blocks:
                lines = block.splitlines()
                if not lines:
                    continue

                first_line = lines[0].strip()
                if not first_line.startswith('Epic:'):
                    continue

                epic_title = first_line.replace('Epic:', '', 1).strip()
                story_parts = re.split(r'(?=^Title:)', block, flags=re.MULTILINE)

                epic_description = ''
                if story_parts:
                    pre_story_text = story_parts[0]
                    desc_match = re.search(r'Epic Description:\s*([^\n]*)', pre_story_text, flags=re.IGNORECASE)
                    if desc_match:
                        epic_description = desc_match.group(1).strip()

                stories = [s.strip() for s in story_parts[1:] if s.strip().startswith('Title:')]
                if not stories:
                    continue

                # Merge into existing epic with same title instead of duplicating
                title_key = epic_title.lower().strip()
                if title_key in seen_titles:
                    seen_titles[title_key]['stories'].extend(stories)
                else:
                    entry = {
                        'epic_title': epic_title,
                        'epic_description': epic_description,
                        'stories': stories
                    }
                    epics.append(entry)
                    seen_titles[title_key] = entry

            return epics
        
        # Handle multiple file uploads
        if files and files[0].filename:
            for file in files:
                if file and file.filename:
                    filename = file.filename
                    file.save(os.path.join(UPLOAD_FOLDER, filename))
                    filenames.append(filename)
        elif text:
            filename = 'pasted_requirement.txt'
            with open(os.path.join(UPLOAD_FOLDER, filename), 'w', encoding='utf-8') as f:
                f.write(text)
            filenames.append(filename)
            all_requirement_text = text
        else:
            return render_template('index.html', error='No input provided')

        # Check for duplicate requirements
        duplicate_check = None
        combined_requirement = all_requirement_text or text
        if combined_requirement:
            duplicate_check = DuplicateDetector.detect_requirement_duplicates(combined_requirement, threshold=0.75)

        parser = DocumentParser(UPLOAD_FOLDER)
        documents = parser.parse_all()
        client = OpenAIClient(API_KEY, ENDPOINT)
        user_stories = {}
        epic_count = 0
        
        try:
            for fname, req_text in documents.items():
                try:
                    enriched_stories = []

                    if generation_mode == 'epics':
                        epic_story_text = client.generate_epics_and_user_stories(req_text)
                        parsed_epics = parse_epics_and_stories(epic_story_text)
                        epic_count += len(parsed_epics)

                        if parsed_epics:
                            for epic in parsed_epics:
                                for story in epic['stories']:
                                    story_data = {
                                        'text': story,
                                        'epic_title': epic['epic_title'],
                                        'epic_description': epic['epic_description'],
                                        'invest_validation': StoryValidator.validate_invest_criteria(story),
                                        'story_points': StoryValidator.estimate_story_points(story)
                                    }
                                    enriched_stories.append(story_data)
                        else:
                            split_stories = split_user_stories(epic_story_text)
                            for story in split_stories:
                                story_data = {
                                    'text': story,
                                    'invest_validation': StoryValidator.validate_invest_criteria(story),
                                    'story_points': StoryValidator.estimate_story_points(story)
                                }
                                enriched_stories.append(story_data)
                    else:
                        stories = client.generate_user_stories(req_text)
                        split_stories = split_user_stories(stories)

                        # Validate each story against INVEST criteria and estimate story points
                        for story in split_stories:
                            story_data = {
                                'text': story,
                                'invest_validation': StoryValidator.validate_invest_criteria(story),
                                'story_points': StoryValidator.estimate_story_points(story)
                            }
                            enriched_stories.append(story_data)
                    
                    user_stories[fname] = enriched_stories
                except APIError as api_err:
                    user_stories[fname] = [{
                        'text': f"Error: {api_err.message}",
                        'error_suggestion': api_err.suggestion,
                        'invest_validation': None,
                        'story_points': None
                    }]
                except Exception as e:
                    user_stories[fname] = [{
                        'text': f"Unexpected Error: {str(e)}",
                        'error_suggestion': 'Please try again or contact support.',
                        'invest_validation': None,
                        'story_points': None
                    }]

            # Get the first file's stories for display
            selected_filename = filenames[0] if filenames else None
            selected_stories = user_stories.get(selected_filename, []) if selected_filename else []

            selected_epic_titles = {
                s.get('epic_title', '').strip().lower()
                for s in selected_stories
                if isinstance(s, dict) and s.get('epic_title')
            }
            selected_epic_count = len(selected_epic_titles)
            
            session['user_stories_enriched'] = user_stories
            session['user_stories'] = [s['text'] if isinstance(s, dict) else s for s in selected_stories]
            session['filename'] = selected_filename
            session['duplicate_check'] = duplicate_check
            session['generation_mode'] = generation_mode
            session['epic_count'] = selected_epic_count

            # Persist the selected output
            if selected_filename:
                output_filename = f"{selected_filename}_user_stories.txt"
                output_path = os.path.join(OUTPUT_FOLDER, output_filename)
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write("\n\n".join(session['user_stories']))

            return render_template(
                'index.html',
                user_stories=selected_stories,
                filename=selected_filename,
                duplicate_check=duplicate_check,
                filenames=filenames,
                generation_mode=generation_mode,
                epic_count=selected_epic_count
            )
        except Exception as e:
            return render_template('index.html', error=f'Processing error: {str(e)}')
    
    # session.pop('user_stories', None)
    # session.pop('user_stories_enriched', None)
    # session.pop('filename', None)
    # session.pop('duplicate_check', None)
    # session.pop('generation_mode', None)
    # session.pop('epic_count', None)
    return render_template('index.html', user_stories=session.get('user_stories'), filename=session.get('filename'))

@app.route('/download/<filename>')
def download_user_stories(filename):
    output_filename = f"{filename}_user_stories.txt"
    return send_from_directory(OUTPUT_FOLDER, output_filename, as_attachment=True)

# --- Main ---
if __name__ == '__main__':
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    app.run(debug=True)




