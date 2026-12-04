import datetime
from pathlib import Path

from fGOdb import Project, SQLiteDB

from core.constants import DBNAME

config_file = Path(__file__).resolve().parents[2] / 'core.cfg'
_project = None
column_names = ['project_name', 'start_date', 'plugin_manager']


def _get_project():
    global _project
    if _project is None:
        _project = Project(SQLiteDB(config_file, DBNAME))
    return _project


def create_new_project(new_project):
    project_name = new_project['project_name']
    try:
        if check_if_project_exists(project_name):
            print(f'... there is an existing project with the name {project_name}. Choose other name!')
        else:
            _get_project().insert(project_name,
                                  new_project['start_date'],
                                  new_project['plugin_manager'] or '')
            print(f'... project created with name {project_name}')
    except Exception as e:
        print(f'... project could not be created because of: {e}')


def update_project(project_name, attribute_name, value):
    try:
        if check_if_project_exists(project_name):
            if attribute_name == 'plugin_manager' and value is None:
                value = ''
            if _get_project().update(project_name, **{attribute_name: value}):
                print(f'... updated project with name {project_name}')
            else:
                print(f'... project could not be updated because of: invalid attribute {attribute_name}')
        else:
            print(f'... there is no project with name {project_name}')
    except Exception as e:
        print(f'... project could not be updated because of: {e}')


def check_if_project_exists(project_name):
    try:
        return _get_project().get(project_name) is not None
    except Exception as e:
        print(f'... could not check projects with name {project_name} because of: {e}')


def delete_project(project_name):
    try:
        if check_if_project_exists(project_name):
            _get_project().delete(project_name)
            print(f'... deleted project with name {project_name}')
        else:
            print(f'... there is no project with name {project_name}')
    except Exception as e:
        print(f'... project could not be deleted because of: {e}')


def list_projects():
    try:
        projects = [
            (name, datetime.datetime.fromtimestamp(start_date).strftime('%d-%m-%Y'), plugin_manager or None)
            for name, start_date, plugin_manager in _get_project().list_all()
        ]
        return column_names, projects
    except Exception as e:
        print(f'... could not check projects because of: {e}')


def get_plugin_manager(project_name):
    try:
        project_data = _get_project().get(project_name)
        return project_data[2] or None
    except Exception as e:
        print(f'... could not check plugin manager for project {project_name} because of: {e}')
