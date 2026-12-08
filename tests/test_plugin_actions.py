import json
from datetime import datetime
from unittest.mock import Mock
from urllib.parse import parse_qs

import pytest
import requests


class LimsRow(dict):
    @property
    def id(self):
        return self['id']


@pytest.fixture
def lims(example_plugin, monkeypatch):
    records = {
        'Project': [LimsRow(id=227, name='Offline project')],
        'Experiments': [LimsRow(id=1, **{'Sample Name': 'Offline sample'})],
        'Datasets': [LimsRow(id=2, **{'Automatic Name': 'Offline dataset'})],
    }
    for function, key in (
        ('fetch_projects', 'Project'),
        ('fetch_experiments', 'Experiments'),
        ('fetch_datasets', 'Datasets'),
    ):
        monkeypatch.setattr(
            example_plugin.generate_metadata, function, Mock(return_value=records[key])
        )
    return records


@pytest.fixture
def generated_metadata(cli, linked_project, lims, tmp_path):
    result = cli(
        'execute', '--name', linked_project, '--action', 'generate-metadata',
        '--lims-project-id', '227',
    )
    assert "'success': True" in result.out
    metadata_path = tmp_path / f'{linked_project}_metadata.json'
    assert json.loads(metadata_path.read_text(encoding='utf-8')) == lims
    return metadata_path


@pytest.fixture
def aria_endpoints(monkeypatch, tmp_path, example_plugin):
    from fGOaria.classes.oauth import OAuth

    class FixedDateTime(datetime):
        @classmethod
        def today(cls):
            return cls(2026, 1, 15)

    monkeypatch.setattr(example_plugin.send_metadata, 'datetime', FixedDateTime)
    login_url = 'https://aria.invalid/oauth/token'
    graphql_url = 'https://aria.invalid/graphql'
    for key, value in {
        'DEV': 'TEST',
        'ARIA_CONNECTION_LOGIN_URL': login_url,
        'ARIA_GQL_TEST': graphql_url,
        'ARIA_CONNECTION_USERNAME': 'offline-user',
        'ARIA_CONNECTION_PASSWORD': 'offline-password',
        'ARIA_CONNECTION_GRANT_TYPE': 'password',
        'ARIA_CONNECTION_SCOPE': 'data',
        'ARIA_CLIENT_ID': 'offline-client',
        'ARIA_CLIENT_SECRET': 'offline-secret',
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv('HOME', str(tmp_path))
    stored_tokens = []
    monkeypatch.setattr(
        OAuth, 'set_token_keyring_data',
        lambda self, token: stored_tokens.append(token.to_dict()),
    )
    monkeypatch.setattr(OAuth, 'get_keyring_token_data', lambda self: stored_tokens[-1])

    calls = []

    def endpoint(request, **kwargs):
        calls.append(request)
        assert request.method == 'POST'
        if request.url == login_url:
            payload = {
                'access_token': 'offline-token', 'refresh_token': 'offline-refresh',
                'expires_in': 3600, 'refresh_token_expires_in': 7200,
                'token_type': 'Bearer',
            }
        else:
            assert request.url == graphql_url
            assert request.headers['Authorization'] == 'Bearer offline-token'
            body = json.loads(request.body)
            query = body['query']
            values = body['variables']
            if 'bucketItems' in query:
                assert values == {'filters': {'aria_id': 2, 'aria_entity_type': 'visit'}}
                payload = {'data': {'bucketItems': []}}
            elif 'createDataBucket' in query:
                payload = {'data': {'createDataBucket': {
                    **values['input'], 'id': 'bucket-1', 'owner': 'offline-user',
                    'created': '2026-01-01', 'updated': '2026-01-01',
                }}}
            elif 'createDataRecord' in query:
                payload = {'data': {'createDataRecord': {
                    **values['input'], 'id': 'record-1',
                }}}
            elif 'createDataField' in query:
                payload = {'data': {'createDataField': {
                    **values['input'], 'id': f'field-{len(calls)}',
                }}}
            else:
                raise AssertionError(f'Unexpected ARIA operation: {query}')
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps(payload).encode('utf-8')
        response.request = request
        response.url = request.url
        return response

    transport = Mock(side_effect=endpoint)
    monkeypatch.setattr(requests.sessions.Session, 'send', transport)
    return calls, transport


def test_generate_metadata(cli, linked_project, generated_metadata, example_plugin):
    generator = example_plugin.generate_metadata
    generator.fetch_projects.assert_called_once_with('227')
    generator.fetch_experiments.assert_called_once_with([227])
    generator.fetch_datasets.assert_called_once_with([227], [1])
    assert generator.db.get_project_value(linked_project, 'metadata_path', '') == str(
        generated_metadata
    )


def test_print_project(cli, linked_project, generated_metadata):
    result = cli('execute', '--name', linked_project, '--action', 'print-project')
    assert 'FandanGO project info:' in result.out
    assert 'metadata_path' in result.out
    assert str(generated_metadata) in result.out
    assert "'success': True" in result.out


def test_send_metadata(cli, linked_project, generated_metadata, aria_endpoints):
    result = cli(
        'execute', '--name', linked_project, '--action', 'send-metadata',
        '--visit-id', '2',
    )
    assert "'success': True" in result.out, result.out
    calls, transport = aria_endpoints
    assert transport.call_count == 6
    login = parse_qs(calls[0].body)
    assert login['username'] == ['offline-user']
    assert login['password'] == ['offline-password']
    payloads = [json.loads(request.body) for request in calls[1:]]
    bucket = payloads[1]['variables']['input']
    assert bucket['aria_id'] == 2
    assert bucket['aria_entity_type'] == 'visit'
    assert bucket['embargoed_until'] == '2029-01-15'
    assert payloads[2]['variables']['input'] == {'bucket': 'bucket-1', 'schema': 'LOGS'}
    metadata = json.loads(generated_metadata.read_text(encoding='utf-8'))
    fields = [payload['variables']['input'] for payload in payloads[3:]]
    assert [json.loads(field['content']) for field in fields] == (
        metadata['Experiments'] + metadata['Datasets']
    )
    assert all(field['record'] == 'record-1' and field['type'] == 'JSON' for field in fields)


def test_generate_metadata_lims_failure(cli, linked_project, example_plugin, monkeypatch, tmp_path):
    monkeypatch.setattr(
        example_plugin.generate_metadata, 'fetch_projects',
        Mock(side_effect=requests.ConnectionError('LIMS unavailable')),
    )
    result = cli(
        'execute', '--name', linked_project, '--action', 'generate-metadata',
        '--lims-project-id', '227',
    )
    assert "'success': False" in result.out
    assert 'metadata could not be retrieved' in result.out
    assert not (tmp_path / f'{linked_project}_metadata.json').exists()


def test_send_metadata_aria_failure(cli, linked_project, generated_metadata, aria_endpoints):
    calls, transport = aria_endpoints
    normal_endpoint = transport.side_effect

    def unavailable_endpoint(request, **kwargs):
        if request.url.endswith('/graphql'):
            calls.append(request)
            response = requests.Response()
            response.status_code = 503
            response.url = request.url
            return response
        return normal_endpoint(request, **kwargs)

    transport.side_effect = unavailable_endpoint
    result = cli(
        'execute', '--name', linked_project, '--action', 'send-metadata',
        '--visit-id', '2',
    )
    assert "'success': False" in result.out
    assert '503' in result.out
    assert len(calls) == 2


def test_send_metadata_missing_file(cli, linked_project, generated_metadata, aria_endpoints):
    generated_metadata.unlink()
    result = cli(
        'execute', '--name', linked_project, '--action', 'send-metadata',
        '--visit-id', '2',
    )
    assert "'success': False" in result.out
    assert 'Experiment metadata not found' in result.out
    assert len(aria_endpoints[0]) == 4


@pytest.mark.parametrize('action, option', [
    ('generate-metadata', '--lims-project-id'), ('send-metadata', '--visit-id'),
])
def test_plugin_required_arguments(cli, linked_project, action, option):
    result = cli('execute', '--name', linked_project, '--action', action, exit_code=2)
    assert option in result.err


def test_plugin_action_listing(cli, linked_project):
    result = cli('execute', '--name', linked_project, '--help')
    for action in ('generate-metadata', 'print-project', 'send-metadata'):
        assert action in result.out


@pytest.mark.parametrize('action, option', [
    ('generate-metadata', '--lims-project-id'), ('send-metadata', '--visit-id'),
])
def test_plugin_action_help(cli, linked_project, action, option):
    result = cli('execute', '--name', linked_project, '--action', action, '--help')
    assert option in result.out


@pytest.mark.parametrize('arguments', [(), ('--name', 'Missing'), ('--action', 'print-project')])
def test_execute_missing_arguments(cli, arguments):
    result = cli('execute', *arguments, exit_code=1)
    assert 'provide a project name and the action' in result.out


@pytest.mark.parametrize('arguments', [('--action', 'print-project'), ('--help',)])
def test_execute_missing_project(cli, arguments):
    result = cli('execute', '--name', 'Missing', *arguments, exit_code=1)
    assert 'There is no project with name Missing' in result.out


@pytest.mark.parametrize('arguments', [('--action', 'print-project'), ('--help',)])
def test_execute_unlinked_project(cli, arguments):
    cli('create-project', '--name', 'Unlinked')
    result = cli('execute', '--name', 'Unlinked', *arguments, exit_code=1)
    assert 'does not have a plugin manager associated' in result.out