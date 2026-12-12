"""The backend serves the built frontend with a fallback to index.html for client routes."""

import importlib

from fastapi.testclient import TestClient


def make_client(tmp_path, monkeypatch):
    (tmp_path / 'assets').mkdir()
    (tmp_path / 'index.html').write_text('<html>app</html>', encoding='utf-8')
    (tmp_path / 'assets' / 'app.js').write_text('console.log(1)', encoding='utf-8')
    (tmp_path.parent / 'secret.txt').write_text('nope', encoding='utf-8')
    import app.main as main

    monkeypatch.setattr(main, 'STATIC_DIR', tmp_path.resolve())
    return TestClient(main.app)


def test_files_routes_and_api_404(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    assert client.get('/').text == '<html>app</html>'
    assert client.get('/assets/app.js').text == 'console.log(1)'
    assert client.get('/jobs/j_1/review').text == '<html>app</html>'
    assert client.get('/../secret.txt').text != 'nope'
    missing = client.get('/api/v1/nothing')
    assert missing.status_code == 404 and missing.json()['error']['code'] == 'NOT_FOUND'
    assert client.get('/api/v1/health').json()['ok'] is True


def test_module_imports_cleanly():
    importlib.import_module('app.main')
