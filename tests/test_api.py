import pytest
from fastapi.testclient import TestClient
from app.main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / 'test.db')) as test_client:
        yield test_client


def test_catalog_and_swagger(client):
    assert client.get('/health').json() == {'status': 'ok'}
    assert len(client.get('/items').json()) == 15
    assert client.get('/docs').status_code == 200
    assert '/users' in client.get('/openapi.json').json()['paths']


def test_complete_flow(client):
    user = client.post('/users', json={'name': 'Ana', 'preferences': ['Terror']})
    assert user.status_code == 201
    uid = user.json()['id']
    item = client.post('/items', json={'title': 'Livro teste', 'author': 'Autor', 'tags': ['terror']})
    assert item.status_code == 201
    result = client.get(f'/users/{uid}/recommendations?limit=1').json()
    assert result['recommendations'][0]['id'] == item.json()['id']
    assert result['recommendations'][0]['score'] == 1
    changed = client.put(f'/users/{uid}/preferences', json={'preferences': ['Romance']})
    assert changed.status_code == 200
    result = client.get(f'/users/{uid}/recommendations?limit=2').json()
    assert len(result['recommendations']) == 2
    assert all('romance' in b['matched_tags'] for b in result['recommendations'])


def test_cold_start(client):
    uid = client.post('/users', json={'name': 'Novo'}).json()['id']
    data = client.get(f'/users/{uid}/recommendations').json()
    assert data['strategy'] == 'catalog_fallback'
    assert all(b['score'] == 0 for b in data['recommendations'])


def test_validation_and_not_found(client):
    assert client.post('/items', json={'title': 'X', 'author': 'Y', 'tags': []}).status_code == 422
    assert client.post('/users', json={'name': 'X', 'preferences': [' ']}).status_code == 422
    assert client.get('/users/999/recommendations').status_code == 404
    assert client.put('/users/999/preferences', json={'preferences': []}).status_code == 404
    assert client.get('/users/1/recommendations?limit=0').status_code == 422


def test_persistence(tmp_path):
    path = tmp_path / 'persist.db'
    with TestClient(create_app(path)) as client:
        uid = client.post('/users', json={'name': 'Ana', 'preferences': ['fantasia']}).json()['id']
    with TestClient(create_app(path)) as client:
        assert client.get(f'/users/{uid}/recommendations').status_code == 200
        assert len(client.get('/items').json()) == 15
