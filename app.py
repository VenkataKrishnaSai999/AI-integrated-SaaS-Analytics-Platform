from flask import Flask, request, jsonify
import pandas as pd
import os
from werkzeug.utils import secure_filename
import json

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'xlsx', 'xls'}

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

SHEET_NAME_MAPPINGS = {
    "brand_share": ["Brand_Share_Cleaned", "Brand Share", "Market Share", "Brand Data"],
    "regional": ["Regional_Cleaned", "Regional Data", "Geography", "Region Performance"],
    "distribution": ["Wtd_Dist_Cleaned", "Distribution", "Weighted Distribution", "Visibility"]
}

def find_sheets(sheet_names):
    """
    Identifies the correct sheets from a list of sheet names based on predefined mappings.
    """
    found_sheets = {}
    sheet_names_lower = [name.lower() for name in sheet_names]

    for sheet_type, possible_names in SHEET_NAME_MAPPINGS.items():
        found_sheet = None
        # First, check for exact matches (case-insensitive)
        for name in possible_names:
            if name.lower() in sheet_names_lower:
                found_sheet = sheet_names[sheet_names_lower.index(name.lower())]
                break

        # If no exact match, try partial match (case-insensitive)
        if not found_sheet:
            for name in possible_names:
                for i, sheet_name_lower in enumerate(sheet_names_lower):
                    if name.lower() in sheet_name_lower:
                        found_sheet = sheet_names[i]
                        break
                if found_sheet:
                    break
        found_sheets[sheet_type] = found_sheet
    return found_sheets

@app.route('/')
def index():
    return "Hello, World! This is the Business Intelligence Analytics Platform."

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part in the request'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected for uploading'}), 400
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        try:
            xls = pd.ExcelFile(filepath)
            sheet_names = xls.sheet_names
            identified_sheets = find_sheets(sheet_names)

            # Check if all critical sheets were found
            if not all(identified_sheets.values()):
                missing = [key for key, value in identified_sheets.items() if not value]
                return jsonify({
                    'error': 'Could not find all required sheets.',
                    'missing_sheets': missing,
                    'uploaded_sheets': sheet_names
                }), 400

            # Read data from identified sheets
            sheet_data = {}
            for sheet_type, sheet_name in identified_sheets.items():
                if sheet_name:
                    df = pd.read_excel(xls, sheet_name=sheet_name)
                    # Convert to JSON and then load it to get a clean list of objects
                    sheet_data[sheet_type] = json.loads(df.to_json(orient='records'))

            return jsonify({
                'message': f'File {filename} uploaded and processed successfully',
                'identified_sheets': identified_sheets,
                'data': sheet_data
            }), 200

        except Exception as e:
            return jsonify({'error': f'Error processing Excel file: {str(e)}'}), 500

    else:
        return jsonify({'error': 'Allowed file types are xls, xlsx'}), 400

if __name__ == '__main__':
    app.run(debug=True)
