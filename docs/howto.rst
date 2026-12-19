###############
 How-to guides
###############

Recipes for common tasks. For background on why directories differ across platforms, see :doc:`explanation`.

*****************
 Common patterns
*****************

.. _creating-directories-safely:

Creating directories safely
===========================

Always create parent directories before writing files:

.. code-block:: python

    from pathlib import Path
    from platformdirs import user_data_path

    data_dir = user_data_path("MyApp")
    db_file = data_dir / "data.db"

    # Create directory if it doesn't exist
    db_file.parent.mkdir(parents=True, exist_ok=True)

    # Now safe to write
    db_file.write_bytes(b"...")

Or use ``ensure_exists=True`` to create directories automatically:

.. code-block:: python

    from platformdirs import PlatformDirs

    dirs = PlatformDirs("MyApp", ensure_exists=True)
    db_file = dirs.user_data_path / "data.db"
    db_file.write_bytes(b"...")  # Directory already exists

Placing a file in a user directory
==================================

:meth:`~platformdirs.api.PlatformDirsABC.place_config_file` returns the path of a file under ``user_config_path`` and
creates the missing directories on the way with mode ``0o700``, as the `XDG base directory specification
<https://specifications.freedesktop.org/basedir/latest/>`_ asks. The process umask still applies to that mode.
Directories that already exist keep their mode, and you write the file yourself:

.. code-block:: python

    from platformdirs import PlatformDirs

    dirs = PlatformDirs("MyApp")
    path = dirs.place_config_file("profiles/default.toml")
    path.write_text('theme = "dark"\n', encoding="utf-8")

``place_data_file``, ``place_cache_file``, ``place_state_file``, ``place_log_file`` and ``place_runtime_file`` do the
same for the matching ``user_*_path``. On Unix, root with ``use_site_for_root`` uses the site path and requests
mode ``0755`` for missing directories, subject to the umask.

Pass a relative file name such as ``"profiles/default.toml"``. A trailing separator or final ``.`` segment raises
:class:`ValueError`, as do empty names, absolute paths, drives, ``..`` segments and null bytes.
On Windows, this also applies to device names such as ``NUL``. A name with an extension such as ``NUL.txt`` raises
:class:`ValueError` only if Windows resolves it to a device.

Handling write errors
=====================

Directory paths may not be writable due to permissions or disk space:

.. code-block:: python

    from platformdirs import user_data_path
    from pathlib import Path
    import tempfile

    data_dir = user_data_path("MyApp")
    data_file = data_dir / "data.json"

    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        data_file.write_text('{"key": "value"}')
    except (OSError, PermissionError) as e:
        # Fallback to temp directory
        temp_dir = Path(tempfile.gettempdir()) / "MyApp"
        temp_dir.mkdir(parents=True, exist_ok=True)
        data_file = temp_dir / "data.json"
        data_file.write_text('{"key": "value"}')

Fixing "writable by another user" errors
========================================

Since 4.14.8, a user directory looked up with ``ensure_exists=True``, or a ``place_*_file`` call, raises
``PermissionError: <dir>, writable by another user`` when any directory on its path is writable by other accounts and
lacks the sticky bit, since another account could replace the path. The error names the first such directory. Runtime
directories also reject group-write. Remove that write permission or add the sticky bit on every directory on the path.

GitLab CI with the Docker executor runs jobs under ``umask 0000``, so ``/builds``, the project directory and a restored
cache are all world-writable. Jobs usually run as root in the container and can fix the modes themselves:

.. code-block:: yaml

    variables:
      XDG_CACHE_HOME: "$CI_PROJECT_DIR/.cache"

    before_script:
      - chmod -R o-w /builds

The `runner feature flag <https://docs.gitlab.com/runner/configuration/feature-flags/>`_
``FF_DISABLE_UMASK_FOR_DOCKER_EXECUTOR: "1"`` in the job's ``variables:`` removes the ``umask 0000`` instead; its
documentation does not state the resulting modes, so check them with ``stat``.

Checking directory writability
==============================

Test if a directory is writable before using it:

.. code-block:: python

    from platformdirs import user_cache_path
    import os

    cache_dir = user_cache_path("MyApp")
    cache_dir.mkdir(parents=True, exist_ok=True)

    if os.access(cache_dir, os.W_OK):
        # Directory is writable
        cache_file = cache_dir / "cache.dat"
        cache_file.write_bytes(b"...")
    else:
        # Handle read-only directory
        print(f"Warning: {cache_dir} is not writable")

Cleaning up cache
=================

Implement cache cleanup based on age or size:

.. code-block:: python

    from platformdirs import user_cache_path
    import time

    cache_dir = user_cache_path("MyApp")
    max_age_days = 30

    if cache_dir.exists():
        now = time.time()
        for item in cache_dir.rglob("*"):
            if item.is_file():
                age_days = (now - item.stat().st_mtime) / 86400
                if age_days > max_age_days:
                    item.unlink()

.. _versioned-data-migration:

Versioned data migration
========================

When using the ``version`` parameter, handle migration between versions:

.. code-block:: python

    from platformdirs import user_data_path
    import shutil

    current_version = "2.0"
    previous_version = "1.0"

    current_dir = user_data_path("MyApp", version=current_version)
    previous_dir = user_data_path("MyApp", version=previous_version)

    if not current_dir.exists() and previous_dir.exists():
        # Migrate data from previous version
        shutil.copytree(previous_dir, current_dir)

Merging config from multiple sources
====================================

Use :meth:`~platformdirs.api.PlatformDirsABC.find_config_files` to find regular files in the order given by
:meth:`~platformdirs.api.PlatformDirsABC.iter_config_paths`. The user directory comes first, so load the files in
reverse order to let user settings override site-wide defaults:

.. code-block:: python

    import json
    from platformdirs import PlatformDirs

    dirs = PlatformDirs("MyApp")
    config = {}

    for config_file in reversed(dirs.find_config_files("config.json")):
        config.update(json.loads(config_file.read_text()))

The same pattern works with :meth:`~platformdirs.api.PlatformDirsABC.find_data_files` for data files.

Finding a file in user or site directories
==========================================

Use :meth:`~platformdirs.api.PlatformDirsABC.find_config_file` to load the copy of a file that wins under the `XDG Base
Directory <https://specifications.freedesktop.org/basedir/latest/#variables>`_ precedence rule, user directory before
site directories, and :meth:`~platformdirs.api.PlatformDirsABC.find_config_files` to get every copy in that order:

.. code-block:: python

    from platformdirs import PlatformDirs

    dirs = PlatformDirs("MyApp", "Acme")
    if (config_file := dirs.find_config_file("config.toml")) is not None:
        print(config_file.read_text())

    for plugin_file in dirs.find_config_files("plugins/enabled.toml"):
        print(plugin_file)

Both search the directories of :meth:`~platformdirs.api.PlatformDirsABC.iter_config_paths` and match regular files only,
so a directory named ``config.toml`` is skipped, as is a directory the user cannot search. They never create a
directory, even with ``ensure_exists=True``.

The name may contain subdirectories. A trailing separator or a final ``.``
segment refers to a directory, so ``find_config_file("config.toml/")`` returns ``None`` and
``find_config_files("config.toml/.")`` returns ``[]``. A null byte, an absolute path, a drive or a ``..`` component
raises :class:`ValueError`. On Windows, device names never match.

The same pair exists for data, cache, state, log and runtime
files, e.g. :meth:`~platformdirs.api.PlatformDirsABC.find_data_file`. A subclass that overrides an ``iter_*_paths``
method changes where the matching pair searches.

Testing code that uses platformdirs
===================================

Wrap the test in :func:`platformdirs.testing.isolated_dirs` to resolve every directory under a temporary root, so the
test never reads or writes the real home and system folders:

.. code-block:: python

    import json

    from platformdirs import PlatformDirs


    def my_app_init(dirs: PlatformDirs) -> dict:
        config_file = dirs.user_config_path / "config.json"
        if config_file.exists():
            return json.loads(config_file.read_text())
        return {}

.. code-block:: python

    # test_my_app.py
    from platformdirs import PlatformDirs
    from platformdirs.testing import isolated_dirs


    def test_loads_config(tmp_path):
        with isolated_dirs(tmp_path):
            config_file = (
                PlatformDirs("MyApp", ensure_exists=True).user_config_path / "config.json"
            )
            config_file.write_text('{"theme": "dark"}')

            assert my_app_init(PlatformDirs("MyApp")) == {"theme": "dark"}

With pytest, request the ``platformdirs_isolated`` fixture instead. platformdirs registers it as a pytest plugin; it
isolates under ``tmp_path`` and yields the root:

.. code-block:: python

    def test_loads_config(platformdirs_isolated):
        config_file = (
            PlatformDirs("MyApp", ensure_exists=True).user_config_path / "config.json"
        )
        config_file.write_text('{"theme": "dark"}')

        assert my_app_init(PlatformDirs("MyApp")) == {"theme": "dark"}

Each kind lands in ``<root>/<kind>``, for example ``<root>/user_config/MyApp``, and the module-level functions follow
the same layout. A relative root is made absolute on entry, so changing the working directory inside the context does
not move it. On Unix, isolation ignores ``use_site_for_root`` so user and site kinds stay separate even for root.

All threads share the same redirect. When contexts overlap, every thread sees the newest active root. Closing an older
context leaves that root in effect. Use separate processes if concurrent tests need different roots.

A forked child inherits the redirect active at the fork. Parent and child can write to the same directory, so keep the
root until the child exits. A spawned child starts with the original paths. With the forkserver start method, the child
inherits the server's state. Isolation applies to :data:`~platformdirs.PlatformDirs`. Other platform classes, such as
:class:`~platformdirs.unix.Unix` on macOS, keep their original paths.

To isolate a spawned worker, enter ``isolated_dirs`` inside the worker. Define the worker at module level and guard
process creation with ``if __name__ == "__main__"``, so the child can import the worker without starting another pool:

.. code-block:: python

    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from platformdirs import PlatformDirs
    from platformdirs.testing import isolated_dirs


    def write_config(root: Path) -> Path:
        with isolated_dirs(root):
            config = PlatformDirs("MyApp").place_config_file("settings.toml")
            config.write_text('theme = "dark"', encoding="utf-8")
            return config


    if __name__ == "__main__":
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            with ProcessPoolExecutor(max_workers=1, mp_context=get_context("spawn")) as pool:
                config = pool.submit(write_config, root / "worker").result()
            assert config == root / "worker" / "user_config" / "MyApp" / "settings.toml"

Give concurrent workers separate roots when their files must not overlap. Keep each root available until its workers
have exited, as the temporary directory above does.

Overriding directories with environment variables
=================================================

On Linux/macOS, set XDG environment variables to redirect directories:

.. code-block:: console

    $ export XDG_CONFIG_HOME="$HOME/.myconfig"
    $ python -c "from platformdirs import user_config_dir; print(user_config_dir('MyApp'))"
    /home/user/.myconfig/MyApp

On Windows, use ``WIN_PD_OVERRIDE_*`` variables:

.. code-block:: console

    > set WIN_PD_OVERRIDE_LOCAL_APPDATA=X:\appdata
    > python -c "from platformdirs import user_cache_dir; print(user_cache_dir('MyApp', 'Acme'))"
    X:\appdata\Acme\MyApp\Cache

See :ref:`xdg-env-vars` for the full list of supported XDG variables, and the :ref:`explanation:Windows` section for all
``WIN_PD_OVERRIDE_*`` variables.

***************************
 Platform-specific recipes
***************************

Windows: controlling the author directory
=========================================

On Windows, ``platformdirs`` creates a two-level directory structure: ``AppData\Local\<appauthor>\<appname>``. When
``appauthor`` is omitted (``None``), it defaults to ``appname``, producing a doubled path like
``AppData\Local\MyApp\MyApp``. Choose the right value based on your needs:

.. code-block:: python

    from platformdirs import user_data_dir

    # Explicit author -- AppData\Local\AcmeCompany\MyApp
    user_data_dir("MyApp", "AcmeCompany")

    # No author -- AppData\Local\MyApp (flat structure)
    user_data_dir("MyApp", appauthor=False)

    # Default (appauthor=None) -- AppData\Local\MyApp\MyApp
    # appauthor falls back to appname
    user_data_dir("MyApp")

Use an explicit author string when you publish multiple apps under the same organization. Use ``appauthor=False`` when
you want a flat structure with just the app name. Only Windows uses ``appauthor`` to build paths.

Windows: roaming vs local profiles
==================================

Use ``roaming=True`` for settings that should sync across domain-joined machines:

.. code-block:: python

    from platformdirs import user_config_path, user_cache_path

    # Synced across domain computers
    roaming_cfg = user_config_path("MyApp", roaming=True)

    # Local to this machine
    local_cache = user_cache_path("MyApp")

macOS: separating data and config
=================================

On macOS, ``user_data_dir`` and ``user_config_dir`` both resolve to ``~/Library/Application Support/AppName``. Use
subdirectories to separate concerns:

.. code-block:: python

    from platformdirs import user_data_path

    app_dir = user_data_path("MyApp")
    config_dir = app_dir / "config"
    databases_dir = app_dir / "databases"

Linux: falling back from site to user config
============================================

Site directories require root privileges. Fall back to user directories for normal users:

.. code-block:: python

    from platformdirs import site_config_path, user_config_path
    import os

    site_cfg = site_config_path("MyApp") / "defaults.conf"

    if os.access(site_cfg.parent, os.W_OK):
        site_cfg.write_text("[defaults]\n")
    else:
        user_cfg = user_config_path("MyApp") / "config.conf"
        user_cfg.parent.mkdir(parents=True, exist_ok=True)
        user_cfg.write_text("[user_settings]\n")

Linux: redirecting user directories when running as root
========================================================

Use ``use_site_for_root=True`` so system services write to ``/usr/local/share`` instead of ``/root``:

.. code-block:: python

    from platformdirs import PlatformDirs
    import os

    if os.geteuid() == 0:
        dirs = PlatformDirs("myservice", use_site_for_root=True)
        # user_data_dir now returns /usr/local/share/myservice
    else:
        dirs = PlatformDirs("myservice")
        # user_data_dir returns ~/.local/share/myservice
