import pytest
from app import app as flask_app
import io
from openpyxl import Workbook
import json

@pytest.fixture
def app():
    flask_app.config.update({
        "TESTING": True,
    })
    yield flask_app

@pytest.fixture
def client(app):
    return app.test_client()

def create_dummy_excel(sheets_config):
    """
    Creates an in-memory Excel file with specified sheets and data.
    sheets_config is a list of tuples: (sheet_name, [header_row], [data_row])
    """
    workbook = Workbook()
    workbook.remove(workbook.active) # Remove default sheet
    for name, header, data in sheets_config:
        sheet = workbook.create_sheet(title=name)
        if header:
            sheet.append(header)
        if data:
            for row in data:
                sheet.append(row)

    excel_file = io.BytesIO()
    workbook.save(excel_file)
    excel_file.seek(0)
    return excel_file

def test_index(client):
    """Test the index route."""
    response = client.get('/')
    assert response.status_code == 200
    assert b"Hello, World!" in response.data

# --- Test File Upload ---

def test_upload_no_file(client):
    """Test upload without a file."""
    response = client.post('/upload')
    assert response.status_code == 400
    assert b'No file part' in response.data

def test_upload_empty_filename(client):
    """Test upload with an empty filename."""
    data = {'file': (io.BytesIO(b""), '')}
    response = client.post('/upload', data=data, content_type='multipart/form-data')
    assert response.status_code == 400
    assert b'No file selected' in response.data

def test_upload_wrong_extension(client):
    """Test upload with a disallowed file extension."""
    data = {'file': (io.BytesIO(b"some content"), 'test.txt')}
    response = client.post('/upload', data=data, content_type='multipart/form-data')
    assert response.status_code == 400
    assert b'Allowed file types' in response.data

# --- Test Sheet Detection & Data Processing ---

def test_upload_success_primary_names(client):
    """Test successful upload with primary sheet names."""
    sheets = [
        ("Brand_Share_Cleaned", ["Brand", "Value"], [["A", 10]]),
        ("Regional_Cleaned", ["Region", "Sales"], [["North", 100]]),
        ("Wtd_Dist_Cleaned", ["Date", "Dist"], [["2023-01-01", 0.5]])
    ]
    excel_file = create_dummy_excel(sheets)
    data = {'file': (excel_file, 'test.xlsx')}
    response = client.post('/upload', data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    json_data = json.loads(response.data)
    assert 'File test.xlsx uploaded and processed successfully' in json_data['message']
    assert json_data['identified_sheets']['brand_share'] == "Brand_Share_Cleaned"
    assert json_data['identified_sheets']['regional'] == "Regional_Cleaned"
    assert json_data['identified_sheets']['distribution'] == "Wtd_Dist_Cleaned"
    assert len(json_data['data']['brand_share']) == 1
    assert json_data['data']['brand_share'][0]['Brand'] == 'A'

def test_upload_success_alternative_names(client):
    """Test successful upload with alternative sheet names."""
    sheets = [
        ("My Brand Data", ["Brand", "Value"], [["B", 20]]),
        ("Geography", ["Region", "Sales"], [["South", 200]]),
        ("Some Distribution Data", ["Date", "Dist"], [["2023-02-01", 0.6]])
    ]
    excel_file = create_dummy_excel(sheets)
    data = {'file': (excel_file, 'test_alt.xlsx')}
    response = client.post('/upload', data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    json_data = json.loads(response.data)
    assert 'File test_alt.xlsx uploaded and processed successfully' in json_data['message']
    assert json_data['identified_sheets']['brand_share'] == "My Brand Data"
    assert json_data['identified_sheets']['regional'] == "Geography"
    assert json_data['identified_sheets']['distribution'] == "Some Distribution Data"
    assert len(json_data['data']['regional']) == 1
    assert json_data['data']['regional'][0]['Region'] == 'South'

def test_upload_missing_sheet(client):
    """Test upload with a missing sheet."""
    sheets = [
        ("Brand_Share_Cleaned", ["Brand", "Value"], [["C", 30]]),
        ("Regional_Cleaned", ["Region", "Sales"], [["East", 300]])
    ]
    excel_file = create_dummy_excel(sheets)
    data = {'file': (excel_file, 'test_missing.xlsx')}
    response = client.post('/upload', data=data, content_type='multipart/form-data')

    assert response.status_code == 400
    json_data = json.loads(response.data)
    assert 'Could not find all required sheets' in json_data['error']
    assert 'distribution' in json_data['missing_sheets']
