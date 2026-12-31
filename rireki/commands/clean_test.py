import os
from unittest.mock import patch

from rireki.core.project import Project
from rireki.testing.cli import Cli
from rireki.testing.test_case import TestCase
from rireki.utils.file_helpers import touch
from rireki.utils.time_helpers import DAY_SECONDS, YEAR_SECONDS, now, set_testing_now


class TestClean(TestCase):

    def setUp(self):
        TestCase.setUp(self)

        set_testing_now(1750000000)

    def tearDown(self):
        TestCase.tearDown(self)

        set_testing_now(None)

    def test_without_installed_projects(self):
        # Execute
        result = Cli.run('clean')

        # Assert
        assert result.exit_code == 0
        assert 'No projects installed!' in result.output

    def test_without_stale_backups(self):
        # Prepare
        project = self._create_project(
            store='local',
            store_config={'path': '/tmp/rireki_testing/store'},
        )

        # Execute
        result = Cli.run('clean')

        # Assert
        assert result.exit_code == 0
        assert f'Project "{project.name}" does not have any stale backups' in result.output
        assert 'Done' in result.output
        assert 'Error' not in result.output

    def test_with_stale_directory_backups(self):
        # Prepare
        project = self._create_project(
            store='local',
            store_config={'path': '/tmp/rireki_testing/store'},
            retention={'last_backups_retention': 1, 'year_backups_retention': 'monthly'}
        )

        today = now()
        yesterday = today - DAY_SECONDS
        last_month = today - 30 * DAY_SECONDS
        last_year = today - YEAR_SECONDS

        touch(f'{self._backup_path(project, today)}/logs.json')
        touch(f'{self._backup_path(project, yesterday)}/logs.json')
        touch(f'{self._backup_path(project, last_month)}/logs.json')
        touch(f'{self._backup_path(project, last_year)}/logs.json')

        # Execute
        result = Cli.run('clean')

        # Assert
        assert result.exit_code == 0
        assert f'Cleaning up {project.name}...' in result.output
        assert str(yesterday) in result.output
        assert 'Done' in result.output
        assert 'Error' not in result.output

        assert os.path.exists(self._backup_path(project, today))
        assert not os.path.exists(self._backup_path(project, yesterday))
        assert os.path.exists(self._backup_path(project, last_month))
        assert os.path.exists(self._backup_path(project, last_year))

    def test_with_stale_file_backups(self):
        # Prepare
        project = self._create_project(
            store='local',
            store_config={'path': '/tmp/rireki_testing/store'},
            driver='files',
            retention={'last_backups_retention': 1, 'year_backups_retention': 'monthly'},
        )

        today = now()
        yesterday = today - DAY_SECONDS
        last_month = today - 30 * DAY_SECONDS
        last_year = today - YEAR_SECONDS

        touch(self._backup_path(project, today, '.zip'))
        touch(self._backup_path(project, yesterday, '.zip'))
        touch(self._backup_path(project, last_month, '.zip'))
        touch(self._backup_path(project, last_year, '.zip'))

        # Execute
        result = Cli.run('clean')

        # Assert
        assert result.exit_code == 0
        assert f'Cleaning up {project.name}...' in result.output
        assert str(yesterday) in result.output
        assert 'Done' in result.output
        assert 'Error' not in result.output

        assert os.path.exists(self._backup_path(project, today, '.zip'))
        assert not os.path.exists(self._backup_path(project, yesterday, '.zip'))
        assert os.path.exists(self._backup_path(project, last_month, '.zip'))
        assert os.path.exists(self._backup_path(project, last_year, '.zip'))

    def test_clean_only_removes_stale_backups_for_the_selected_project(self):
        project = self._create_project(
            name='site',
            retention={'last_backups_retention': 1, 'year_backups_retention': 'none', 'ancient_backups_retention': 'none'},
        )
        path = project.store.path
        keep = [
            'site-backup-2025-06-15-1750000000.zip',
            'site-backup-copy-backup-2025-06-14-1749913600.zip',
            'other-backup-2025-06-14-1749913600/logs.json',
            'invoice-2026.pdf',
            'site-backup-2025-06-12-1749740800',
            '1749913600.zip',
            'site-backup-2025-06-14-1749913600.zip.notes',
            'site-backup-2025-06-14-1749913600.zip/notes.txt',
        ]
        for name in keep:
            touch(f'{path}/{name}')
        stale = f'{path}/site-backup-2025-06-13-1749827200.tar'
        touch(stale)

        result = Cli.run('clean', project.name)

        assert result.exit_code == 0
        assert not os.path.exists(stale)
        for name in keep:
            assert os.path.exists(f'{path}/{name}'), name

    def test_dry_run_lists_only_stale_backups_without_removing_them(self):
        project = self._create_project(retention={'last_backups_retention': 1})
        latest = self._backup_path(project, now(), '.zip')
        stale = self._backup_path(project, now() - DAY_SECONDS, '.zip')
        touch(latest)
        touch(stale)

        with patch.object(Project, 'remove_backup') as remove:
            result = Cli.run('clean', project.name, '--dry-run', '--timestamps')

        assert result.exit_code == 0
        assert f'Would remove {os.path.basename(stale)}' in result.output
        assert os.path.basename(latest) not in result.output
        remove.assert_not_called()
        assert os.path.exists(stale)
        assert os.path.exists(latest)

        result = Cli.run('clean', project.name)

        assert result.exit_code == 0
        assert not os.path.exists(stale)
        assert os.path.exists(latest)

    def test_dry_run_without_project_previews_each_project(self):
        projects = [
            self._create_project(name=name, retention={'last_backups_retention': 1})
            for name in ('first', 'second')
        ]
        for project in projects:
            touch(f'{self._backup_path(project, now())}/logs.json')
            touch(f'{self._backup_path(project, now() - DAY_SECONDS)}/logs.json')

        result = Cli.run('clean', '--dry-run')

        assert result.exit_code == 0
        assert result.output.count('Would remove') == 2
        for project in projects:
            stale = self._backup_path(project, now() - DAY_SECONDS)
            assert os.path.basename(stale) in result.output
            assert os.path.exists(f'{stale}/logs.json')

    def test_clean_failure_exits_with_error_code(self):
        # Prepare
        project = self._create_project(
            store='local',
            store_config={'path': '/tmp/rireki_testing/store'},
            retention={'last_backups_retention': 1, 'year_backups_retention': 'monthly'},
        )

        today = now()
        yesterday = today - DAY_SECONDS
        touch(f'{self._backup_path(project, today)}/logs.json')
        touch(f'{self._backup_path(project, yesterday)}/logs.json')

        with patch.object(Project, 'remove_backup', side_effect=Exception('Permission denied')):
            # Execute
            result = Cli.run('clean')

        # Assert
        assert result.exit_code == 1
        assert 'Error: Permission denied' in result.output
        assert 'Done' not in result.output

    def test_clean_uninstalled_project_exits_with_error_code(self):
        # Execute
        result = Cli.run('clean', 'non_existent_project')

        # Assert
        assert result.exit_code == 1
        assert 'Project with name "non_existent_project" is not installed!' in result.output
