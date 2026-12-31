# Rireki [![Github Actions Status](https://github.com/noeldemartin/rireki/workflows/Testing/badge.svg)](https://github.com/noeldemartin/rireki/actions)

CLI backup tool. Schedule backups and keep your precious data safe.

Learn more about my self-hosting set up here: [Programming Patterns: Self-hosting](https://noeldemartin.com/blog/programming-patterns-self-hosting).

## Installation

Install the rireki cli running the following command:

```sh
pipx install rireki
```

You need to call `rireki backup` in order for backups to be performed, and `rireki clean` to perform clean up. For example, you could use the following crontab configuration to perform backup checks every hour:

```sh
0 * * * * /home/{username}/.local/bin/rireki backup --timestamps >> /var/log/cron-rireki.log 2>> /var/log/cron-rireki.log
10 7 * * * /home/{username}/.local/bin/rireki clean --timestamps >> /var/log/cron-rireki.log 2>> /var/log/cron-rireki.log
```

**Note:** Make sure to specify the actual binary location (find out by running `which rireki`), as `cron` runs with a restricted `PATH` by default and will not find binaries in user paths like `~/.local/bin`. Also keep in mind that by default the command will read the projects from the home folder of the current user. This can be overridden by setting the `RIREKI_HOME` environment variable. Also make sure that the `/var/log/cron-rireki.log` file exists and is writable by the crontab user.

## Usage

Get detailed information running `rireki --help`.

There are three core concepts on how rireki manages backups:

- **Projects:** A project is something you want to back up. For example a website database or a collection of files.

- **Drivers:** A driver is the program used to create the backup files. For example zipping up a folder or dumping a database.

- **Stores:** A store is the program used to save the backup files created with a driver. For example copying them to a local folder or uploading them to a 3rd party service.

In order to install a new project to backup, a configuration file can be added to `~/.rireki/projects/{project-name}.conf`. This will be a [toml](https://github.com/toml-lang/toml) configuration file. It can either be created manually or calling `rireki add {project-name}`.

Additionally, projects can have the following configurations:

| property                  | type                                       | description  |
| ------------------------- |--------------------------------------------| -------------|
| name                      | `string`                                   | Name of the project. |
| last_backups_retention    | `integer`                                  | Number of newest backups to retain on cleanup (defaults to 7). |
| year_backups_retention    | `"monthly" | "weekly" | "none"`            | Frequency of backups newer than a year to retain on cleanup (defaults to `monthly`). |
| ancient_backups_retention | `"yearly" | "monthly" | "weekly" | "none"` | Frequency of backups older than a year to retain on cleanup (defaults to `yearly`). |

### Preview cleanup

Run `rireki clean --dry-run` to list the backups that the current retention settings would remove.
For a single project, run `rireki clean foobar --dry-run`. This leaves the files and directories untouched.
Run the command again without `--dry-run` to apply the policy. Rireki recalculates the list on each run.

### Drivers

#### Files

This driver creates an archive with files copied from the local filesystem. The archive will be a zip file if possible or a tar file.

It needs the following configuration:

| property      | type          | description  |
| ------------- |---------------| -------------|
| name          | `"files"`     | The name of the driver. |
| frequency     | `integer`     | The frequency in minutes at which new backups should be made. |
| paths         | `string[]`    | Folders or files that will be included in the archive. |

#### Custom

This driver can be used if backing up a project is not supported by any of the other drivers. It consists of a custom script that will be called to generate the backup artifacts. The backup files should be placed on a path indicated by the `RIREKI_BACKUP_PATH` env variable.

Once the script has completed, a file named `logs.json` will also be placed on the path with the standard output and standard error printed by the script.

It needs the following configuration:

| property      | type          | description  |
| ------------- |---------------| -------------|
| name          | `"custom"`    | The name of the driver. |
| frequency     | `integer`     | The frequency in minutes at which new backups should be made. |
| command       | `string`      | Command to call in order to perform backups. |
| timeout       | `integer`     | Number of seconds where the command will be timed out and the backup will fail. |

### Stores

#### Local

This store copies the backups to a folder in the same filesystem.

Rireki identifies backups by their generated names, such as `my-site-backup-2026-09-04-1788480000.zip`.
Only matching directories and `.zip` or `.tar` files count towards a project's schedule and retention policy.
Renamed backups that no longer match are ignored. Use separate folders for projects whose names produce
the same slug (for example, `My Site` and `my-site`).

It needs the following configuration:

| property      | type          | description  |
| ------------- |---------------| -------------|
| name          | `"local"`     | The name of the store. |
| path          | `string`      | The path of the folder where the backups will be copied. |

### An example config file

For example, to backup a project named "Foobar" using the `files` driver and the `local` store we would create the following file at `~/.rireki/projects/foobar.conf`:

```toml
name="foobar"

[driver]
name="files"
paths=["/path/to/data/folder"]
frequency=1440

[store]
name="local"
path="/path/to/backups/folder"
```

As mentioned before, you could call `rireki add foobar` to create this file.

## Development

Run tests with `pytest` and lint your code with `ruff check` (see the [Github Actions configuration](.github/workflows/testing.yml) for more details).
