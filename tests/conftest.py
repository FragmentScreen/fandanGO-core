import configparser
import importlib.util
import socket
import subprocess
import sys
from importlib.metadata import entry_points
from pathlib import Path

import pytest

from core.__main__ import main


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def deny_network(*args, **kwargs):
        raise AssertionError('Network access is forbidden during tests')

    monkeypatch.setattr(socket.socket, 'connect', deny_network)
    monkeypatch.setattr(socket.socket, 'connect_ex', deny_network)
    monkeypatch.setattr(socket, 'create_connection', deny_network)
    monkeypatch.setattr(socket, 'getaddrinfo', deny_network)

    def deny_subprocess(*args, **kwargs):
        raise AssertionError('Subprocesses must be mocked during tests')

    monkeypatch.setattr(subprocess, 'Popen', deny_subprocess)


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    from core.db import sqlite_db

    config = tmp_path / 'core.cfg'
    config.write_text(f'[DDBB]\nDDBB_PATH = {tmp_path}\n', encoding='utf-8')
    monkeypatch.setattr(sqlite_db, 'config_file', config)
    monkeypatch.setattr(sqlite_db, '_project', None)
    return sqlite_db


@pytest.fixture
def sqlite_db(isolated_database):
    return isolated_database


@pytest.fixture
def cli(monkeypatch, capsys):
    def invoke(*arguments, exit_code=0):
        monkeypatch.setattr(sys, 'argv', ['fandanGO', *arguments])
        try:
            main()
        except SystemExit as error:
            assert error.code == exit_code
        else:
            assert exit_code == 0
        return capsys.readouterr()

    return invoke


@pytest.fixture
def example_plugin(tmp_path, monkeypatch):
    import dotenv

    spec = importlib.util.find_spec('example')
    if spec is None:
        pytest.fail('Install fandanGO-example in editable mode before running tests')
    plugin_path = Path(spec.origin).parent
    monkeypatch.syspath_prepend(str(plugin_path))
    monkeypatch.setattr(dotenv, 'load_dotenv', lambda *args, **kwargs: False)

    config = tmp_path / 'plugin.cfg'
    config.write_text(
        f'[DDBB]\nDDBB_PATH = {tmp_path}\n'
        f'[METADATA]\nOUTPUT_PATH = {tmp_path}\n',
        encoding='utf-8',
    )
    read_config = configparser.ConfigParser.read

    def read_test_config(parser, filenames, encoding=None):
        if isinstance(filenames, (str, Path)) and Path(filenames).name == 'plugin.cfg':
            filenames = str(config)
        return read_config(parser, filenames, encoding=encoding)

    monkeypatch.setattr(configparser.ConfigParser, 'read', read_test_config)
    installed = entry_points().select(group='fandango.plugin', name='fandanGO-example')
    plugin = next(iter(installed)).load()
    monkeypatch.setattr(plugin.Plugin, 'allowed_args', {})
    monkeypatch.setattr(plugin.Plugin, 'methods', {})
    monkeypatch.setattr(plugin.generate_metadata, 'metadata_output_path', str(tmp_path))
    return plugin


@pytest.fixture
def linked_project(cli, example_plugin, sqlite_db):
    cli('create-project', '--name', 'OfflineProject')
    cli('link-project', '--name', 'OfflineProject', '--plugin', 'fandanGO-example')
    assert sqlite_db.get_plugin_manager('OfflineProject') == 'fandanGO-example'
    return 'OfflineProject'