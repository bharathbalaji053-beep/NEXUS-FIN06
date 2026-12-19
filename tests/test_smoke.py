import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault('NEXUS_DATA_DIR', tempfile.mkdtemp(prefix='nexus-test-'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.main import app


def test_core_api_and_redesigned_workspace():
    with TestClient(app) as client:
        page = client.get('/')
        assert page.status_code == 200
        assert 'overview-hero' in page.text
        assert 'page-graphtwin' in page.text
        assert client.get('/api/health').json()['status'] == 'ok'
        assert client.get('/api/dashboard').status_code == 200
        assert client.get('/api/alerts').status_code == 200
        assert client.get('/api/graph').status_code == 200
        assert client.get('/api/transactions').status_code == 200
        assert client.get('/api/accounts').status_code == 200
        assert client.get('/api/cases').status_code == 200
        assert client.get('/api/analytics').status_code == 200
