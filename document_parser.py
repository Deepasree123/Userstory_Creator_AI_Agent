 
import docx
import os

class DocumentParser:
    def __init__(self, input_dir):
        self.input_dir = input_dir


    def parse_docx(self, file_path):
        doc = docx.Document(file_path)
        return "\n".join([para.text for para in doc.paragraphs])

    def parse_txt(self, file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()

    def parse_all(self):
        documents = {}
        for filename in os.listdir(self.input_dir):
            file_path = os.path.join(self.input_dir, filename)
            if filename.lower().endswith('.docx'):
                documents[filename] = self.parse_docx(file_path)
            elif filename.lower().endswith('.txt'):
                documents[filename] = self.parse_txt(file_path)
        return documents
