import sys
from unittest.mock import Mock, call

import pytest


@pytest.fixture
def pip_call(monkeypatch):
    pip = Mock(return_value=0)
    monkeypatch.setattr('core.actions.install_plugin.subprocess.call', pip)
    monkeypatch.setattr('core.actions.install_plugin.reload', Mock())
    return pip


def test_install_example_plugin(cli, example_plugin, pip_call, tmp_path):
    source = tmp_path / 'fandanGO-example'
    source.mkdir()
    cli('install-plugin', '--plugin', str(source))
    pip_call.assert_called_once_with([
        sys.executable, '-m', 'pip', 'install', '-e', str(source),
    ])


def test_uninstall_plugin(cli, pip_call):
    cli('uninstall-plugin', '--plugin', 'fandanGO-example')
    pip_call.assert_called_once_with([
        sys.executable, '-m', 'pip', 'uninstall', 'fandanGO-example',
    ])


def test_install_missing_path(cli, pip_call, tmp_path):
    result = cli('install-plugin', '--plugin', str(tmp_path / 'missing'), exit_code=1)
    assert "Couldn't find plugin name" in result.out
    pip_call.assert_not_called()


def test_install_non_plugin_rolls_back(cli, pip_call, tmp_path):
    source = tmp_path / 'not-a-fandango-plugin'
    source.mkdir()
    result = cli('install-plugin', '--plugin', str(source), exit_code=1)
    assert 'Uninstalling it' in result.out
    assert pip_call.call_args_list == [
        call([sys.executable, '-m', 'pip', 'install', '-e', str(source)]),
        call([sys.executable, '-m', 'pip', 'uninstall', source.name, '-y']),
    ]