import csv
import json
from io import StringIO, BytesIO
from datetime import datetime

class ExportUtils:
    """Utilities for exporting user stories and test cases in various formats."""
    
    @staticmethod
    def stories_to_csv(stories, filename=None):
        """
        Converts stories to CSV format.
        Returns: CSV string or writes to file.
        """
        output = StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Story Number', 'Title', 'User Story', 'Description', 'Acceptance Criteria', 'Generated Date'])
        
        # Parse and write stories
        for idx, story in enumerate(stories, 1):
            lines = story.split('\n')
            title = ''
            user_story_text = ''
            description = ''
            acceptance_criteria = ''
            
            current_section = None
            for line in lines:
                if 'Title:' in line:
                    title = line.replace('Title:', '').strip()
                elif 'User Story:' in line:
                    current_section = 'user_story'
                elif 'Description' in line or 'Context' in line:
                    current_section = 'description'
                elif 'Acceptance Criteria' in line:
                    current_section = 'acceptance'
                elif current_section == 'user_story' and line.strip():
                    user_story_text += line + ' '
                elif current_section == 'description' and line.strip():
                    description += line + ' '
                elif current_section == 'acceptance' and line.strip():
                    acceptance_criteria += line + '\n'
            
            writer.writerow([
                f'US_{idx:03d}',
                title.strip(),
                user_story_text.strip(),
                description.strip(),
                acceptance_criteria.strip(),
                datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            ])
        
        return output.getvalue()
    
    @staticmethod
    def test_cases_to_csv(test_cases):
        """
        Converts test cases to CSV format.
        Returns: CSV string
        """
        output = StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            'User Story #',
            'Test Case #',
            'Test Case Name',
            'Test Description',
            'Severity',
            'Step #',
            'Test Steps',
            'Expected Result'
        ])
        
        # Write test cases
        for test_case in test_cases:
            writer.writerow([
                test_case.get('User Story #', ''),
                test_case.get('Test Case #', ''),
                test_case.get('Test Case Name', ''),
                test_case.get('Test Description', ''),
                test_case.get('Severity', ''),
                test_case.get('Step #', ''),
                test_case.get('Test Steps', ''),
                test_case.get('Expected Result', '')
            ])
        
        return output.getvalue()
    
    @staticmethod
    def stories_to_json(stories):
        """
        Converts stories to JSON format.
        Returns: JSON string
        """
        stories_list = []
        for idx, story in enumerate(stories, 1):
            lines = story.split('\n')
            story_obj = {
                'id': f'US_{idx:03d}',
                'title': '',
                'user_story': '',
                'description': '',
                'acceptance_criteria': [],
                'dependencies': [],
                'in_scope': [],
                'out_scope': [],
                'generated_date': datetime.now().isoformat()
            }
            
            current_section = None
            current_criterion = ''
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                if 'Title:' in line:
                    story_obj['title'] = line.replace('Title:', '').strip()
                elif 'User Story:' in line:
                    current_section = 'user_story'
                elif 'Description' in line or 'Context' in line:
                    current_section = 'description'
                elif 'Acceptance Criteria' in line:
                    current_section = 'acceptance'
                elif 'Dependencies' in line:
                    current_section = 'dependencies'
                elif 'In-Scope' in line:
                    current_section = 'in_scope'
                elif 'Out-of-Scope' in line:
                    current_section = 'out_scope'
                elif 'Scenario' in line and current_section == 'acceptance':
                    if current_criterion:
                        story_obj['acceptance_criteria'].append(current_criterion)
                    current_criterion = line
                elif current_section == 'user_story':
                    story_obj['user_story'] += line + '\n'
                elif current_section == 'description':
                    story_obj['description'] += line + '\n'
                elif current_section == 'acceptance':
                    current_criterion += '\n' + line
                elif current_section == 'dependencies':
                    story_obj['dependencies'].append(line)
                elif current_section == 'in_scope':
                    story_obj['in_scope'].append(line)
                elif current_section == 'out_scope':
                    story_obj['out_scope'].append(line)
            
            if current_criterion and current_section == 'acceptance':
                story_obj['acceptance_criteria'].append(current_criterion)
            
            stories_list.append(story_obj)
        
        return json.dumps(stories_list, indent=2)
    
    @staticmethod
    def generate_pdf_content(stories):
        """
        Generates PDF content for user stories with complete details.
        Returns: PDF bytes
        """
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Preformatted
            from reportlab.lib import colors
            from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
            from datetime import datetime
            
            buffer = BytesIO()
            doc = SimpleDocTemplate(
                buffer, 
                pagesize=letter, 
                topMargin=0.5*inch, 
                bottomMargin=0.5*inch,
                leftMargin=0.5*inch,
                rightMargin=0.5*inch
            )
            elements = []
            
            styles = getSampleStyleSheet()
            
            # Define custom styles
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=22,
                textColor=colors.HexColor('#4f8cff'),
                spaceAfter=6,
                alignment=TA_CENTER
            )
            
            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Normal'],
                fontSize=10,
                textColor=colors.HexColor('#666666'),
                spaceAfter=20,
                alignment=TA_CENTER
            )
            
            story_heading_style = ParagraphStyle(
                'StoryHeading',
                parent=styles['Heading2'],
                fontSize=13,
                textColor=colors.HexColor('#2c5aa0'),
                spaceAfter=8,
                spaceBefore=12,
                fontName='Helvetica-Bold'
            )
            
            section_style = ParagraphStyle(
                'SectionHeading',
                parent=styles['Heading3'],
                fontSize=11,
                textColor=colors.HexColor('#4f8cff'),
                spaceAfter=4,
                spaceBefore=6,
                fontName='Helvetica-Bold'
            )
            
            body_style = ParagraphStyle(
                'BodyText',
                parent=styles['Normal'],
                fontSize=9,
                alignment=TA_JUSTIFY,
                spaceAfter=6,
                leading=12
            )
            
            # Add title and metadata
            elements.append(Paragraph('User Stories Report', title_style))
            elements.append(Paragraph(f'Generated on {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', subtitle_style))
            elements.append(Spacer(1, 0.2*inch))
            
            # Process each story
            for idx, story in enumerate(stories, 1):
                story_id = f'US_{idx:03d}'
                elements.append(Paragraph(f'{story_id} - User Story {idx}', story_heading_style))
                
                # Parse story sections
                lines = story.split('\n')
                current_section = None
                section_content = {}
                current_content = []
                
                for line in lines:
                    stripped_line = line.strip()
                    
                    # Detect section headers
                    if any(header in line for header in ['Title:', 'User Story:', 'Description:', 'Context:', 
                                                           'Acceptance Criteria:', 'Dependencies:', 'In-Scope:', 
                                                           'Out-of-Scope:', 'Technical Details:', 'Business Value:']):
                        if current_section and current_content:
                            section_content[current_section] = '\n'.join(current_content).strip()
                        
                        if 'Title:' in line:
                            current_section = 'title'
                            section_content[current_section] = line.replace('Title:', '').strip()
                            current_section = None
                        elif 'User Story:' in line:
                            current_section = 'user_story'
                        elif 'Description:' in line or 'Context:' in line:
                            current_section = 'description'
                        elif 'Acceptance Criteria:' in line:
                            current_section = 'acceptance_criteria'
                        elif 'Dependencies:' in line:
                            current_section = 'dependencies'
                        elif 'In-Scope:' in line:
                            current_section = 'in_scope'
                        elif 'Out-of-Scope:' in line:
                            current_section = 'out_scope'
                        elif 'Technical Details:' in line:
                            current_section = 'technical_details'
                        elif 'Business Value:' in line:
                            current_section = 'business_value'
                        current_content = []
                    elif current_section and stripped_line:
                        current_content.append(line)
                
                if current_section and current_content:
                    section_content[current_section] = '\n'.join(current_content).strip()
                
                # Display story title
                if 'title' in section_content:
                    elements.append(Paragraph(f"<b>Title:</b> {section_content['title']}", body_style))
                
                # Display User Story
                if 'user_story' in section_content:
                    elements.append(Paragraph('User Story:', section_style))
                    elements.append(Paragraph(section_content['user_story'], body_style))
                    elements.append(Spacer(1, 0.05*inch))
                
                # Display Description
                if 'description' in section_content:
                    elements.append(Paragraph('Description / Context:', section_style))
                    elements.append(Paragraph(section_content['description'], body_style))
                    elements.append(Spacer(1, 0.05*inch))
                
                # Display Acceptance Criteria
                if 'acceptance_criteria' in section_content:
                    elements.append(Paragraph('Acceptance Criteria:', section_style))
                    criteria_text = section_content['acceptance_criteria'].replace('\n', '<br/>')
                    elements.append(Paragraph(criteria_text, body_style))
                    elements.append(Spacer(1, 0.05*inch))
                
                # Display Dependencies
                if 'dependencies' in section_content and section_content['dependencies']:
                    elements.append(Paragraph('Dependencies:', section_style))
                    deps_text = section_content['dependencies'].replace('\n', '<br/>')
                    elements.append(Paragraph(deps_text, body_style))
                    elements.append(Spacer(1, 0.05*inch))
                
                # Display In-Scope
                if 'in_scope' in section_content and section_content['in_scope']:
                    elements.append(Paragraph('In-Scope:', section_style))
                    scope_text = section_content['in_scope'].replace('\n', '<br/>')
                    elements.append(Paragraph(scope_text, body_style))
                    elements.append(Spacer(1, 0.05*inch))
                
                # Display Out-of-Scope
                if 'out_scope' in section_content and section_content['out_scope']:
                    elements.append(Paragraph('Out-of-Scope:', section_style))
                    out_scope_text = section_content['out_scope'].replace('\n', '<br/>')
                    elements.append(Paragraph(out_scope_text, body_style))
                    elements.append(Spacer(1, 0.05*inch))
                
                # Display Technical Details
                if 'technical_details' in section_content and section_content['technical_details']:
                    elements.append(Paragraph('Technical Details:', section_style))
                    tech_text = section_content['technical_details'].replace('\n', '<br/>')
                    elements.append(Paragraph(tech_text, body_style))
                    elements.append(Spacer(1, 0.05*inch))
                
                # Display Business Value
                if 'business_value' in section_content and section_content['business_value']:
                    elements.append(Paragraph('Business Value:', section_style))
                    value_text = section_content['business_value'].replace('\n', '<br/>')
                    elements.append(Paragraph(value_text, body_style))
                    elements.append(Spacer(1, 0.05*inch))
                
                # Add page break after each story for better readability
                if idx < len(stories):
                    elements.append(PageBreak())
            
            doc.build(elements)
            buffer.seek(0)
            return buffer.getvalue()
        
        except ImportError:
            raise ImportError("reportlab is required for PDF export. Install it using: pip install reportlab")
