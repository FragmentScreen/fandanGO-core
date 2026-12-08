import sys
from unittest.mock import Mock

import pytest

from core.__main__ import runCmd


def test_project_lifecycle(cli, sqlite_db):
    created = cli('create-project', '--name', 'OfflineProject')
    assert 'project created with name OfflineProject' in created.out
    assert sqlite_db.check_if_project_exists('OfflineProject')
    assert sqlite_db.get_plugin_manager('OfflineProject') is None

    listed = cli('list-projects')
    assert 'OfflineProject' in listed.out
    assert 'project_name' in listed.out

    deleted = cli('delete-project', '--name', 'OfflineProject')
    assert 'deleted project with name OfflineProject' in deleted.out
    assert not sqlite_db.check_if_project_exists('OfflineProject')
    assert 'OfflineProject' not in cli('list-projects').out


@pytest.mark.parametrize('arguments', [(), ('help',), ('--help',), ('unknown',)])
def test_main_help(cli, arguments):
    result = cli(*arguments)
    assert 'Usage: fandanGO' in result.out
    assert 'create-project' in result.out
    assert 'execute' in result.out


@pytest.mark.parametrize('action', [
    'create-project', 'delete-project', 'list-projects', 'link-project',
    'install-plugin', 'uninstall-plugin', 'execute',
])
def test_action_help(cli, action):
    result = cli(action, '--help')
    assert 'usage:' in result.out.lower()
    assert action in result.out


@pytest.mark.parametrize('action', [
    'create-project', 'delete-project', 'link-project',
    'install-plugin', 'uninstall-plugin',
])
def test_missing_required_arguments(cli, action, sqlite_db):
    result = cli(action, exit_code=1)
    assert 'Incorrect usage' in result.out
    assert sqlite_db.list_projects()[1] == []


@pytest.mark.parametrize('name', ['invalid-name', 'invalid_name', 'with space', '../path', ''])
def test_invalid_project_name(cli, name, sqlite_db):
    result = cli('create-project', '--name', name, exit_code=2)
    assert 'Only alphanumeric characters are allowed' in result.err
    assert sqlite_db.list_projects()[1] == []


def test_duplicate_project(cli, sqlite_db):
    cli('create-project', '--name', 'Duplicate')
    result = cli('create-project', '--name', 'Duplicate')
    assert 'existing project with the name Duplicate' in result.out
    assert len(sqlite_db.list_projects()[1]) == 1


def test_link_installed_plugin(cli, linked_project, sqlite_db):
    assert sqlite_db.get_plugin_manager(linked_project) == 'fandanGO-example'
    assert 'fandanGO-example' in cli('list-projects').out


def test_link_uninstalled_plugin(cli, sqlite_db):
    cli('create-project', '--name', 'Unlinked')
    result = cli(
        'link-project', '--name', 'Unlinked', '--plugin', 'not-an-installed-plugin',
        exit_code=1,
    )
    assert "Couldn't find entrypoint" in result.out
    assert sqlite_db.get_plugin_manager('Unlinked') is None


def test_link_requires_plugin(cli):
    result = cli('link-project', '--name', 'Unlinked', exit_code=1)
    assert 'Incorrect usage' in result.out


def test_delete_missing_project(cli):
    result = cli('delete-project', '--name', 'Missing')
    assert 'there is no project with name Missing' in result.out


def test_pip_action_forwards_arguments_and_exit_code(cli, monkeypatch):
    call = Mock(return_value=7)
    monkeypatch.setattr('core.__main__.subprocess.call', call)
    cli('pip', 'show', 'fandanGO-example', exit_code=7)
    call.assert_called_once_with('pip "show" "fandanGO-example" ', shell=True)


def test_run_command_quotes_list_arguments(monkeypatch):
    call = Mock(return_value=0)
    monkeypatch.setattr('core.__main__.subprocess.call', call)
    with pytest.raises(SystemExit) as error:
        runCmd(sys.executable, ['path with spaces', '--help'])
    assert error.value.code == 0
    call.assert_called_once_with(
        f'{sys.executable} "path with spaces" "--help"', shell=True
    )