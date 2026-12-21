############################
 Understanding platformdirs
############################

*************************
 Why platformdirs exists
*************************

Every operating system has its own conventions for where applications should store data, configuration, cache, and logs.
A macOS app puts preferences under ``~/Library``, a Linux app follows the XDG Base Directory Specification, and a
Windows app uses ``AppData``. Hard-coding any of these paths makes an application non-portable.

``platformdirs`` solves this by detecting the current platform at runtime and returning the correct directory for each
purpose. Application authors write platform-agnostic code while end users get paths that follow their OS conventions.

******************************
 Choosing the right directory
******************************

The first question is always: who owns this data? **App-internal data** — databases, caches, config files, logs — goes
in an app dir scoped to your app name. **User-facing data** — files the user would browse to directly — goes in a media
dir that sits alongside their documents, music, and photos.

Within app dirs, the next question is whether the data is essential. If it can be regenerated, use ``cache`` (fast
lookups) or ``runtime`` (session-only sockets and PIDs). If it is important but not critical, use ``state`` (window
positions, recent files). For settings use ``config``; on macOS, ``preference`` gives you the separate
``~/Library/Preferences`` location that Apple convention expects. Use ``data`` for everything else that must survive app
updates.

Within media dirs, pick the folder that matches the file's type from the user's perspective — not what your app does
with it. A font your app installs for the user goes in ``fonts``, not ``data``.

.. mermaid::

    flowchart TD
        A([What kind of data?]) --> B{Belongs to the app<br/>or to the user?}

        B -- App internal --> C{Can it be deleted<br/>without data loss?}
        C -- Yes --> D{Speeds things up?}
        D -- Yes --> CACHE[cache dir]
        D -- No --> E{Temporary for<br/>this session only?}
        E -- Yes --> RUNTIME[runtime dir]
        E -- No --> STATE[state dir]
        C -- No --> F{What kind?}
        F -- Settings / options --> CONFIG[config dir]
        F -- macOS preferences --> PREF[preference dir]
        F -- Log file --> LOG[log dir]
        F -- Everything else --> DATA[data dir]

        B -- User-facing file --> G{File type?}
        G -- Document / report --> DOC[documents dir]
        G -- Downloaded content --> DL[downloads dir]
        G -- Image --> PIC[pictures dir]
        G -- Video --> VID[videos dir]
        G -- Audio --> MUS[music dir]
        G -- Font --> FONT[fonts dir]
        G -- Template --> TMPL[templates dir]
        G -- Project / code --> PROJ[projects dir]
        G -- Desktop shortcut --> DESK[desktop dir]
        G -- Share with others --> PUB[publicshare dir]

        style A  fill:#1e40af,stroke:#1e3a8a,color:#fff
        style B  fill:#d97706,stroke:#b45309,color:#fff
        style C  fill:#d97706,stroke:#b45309,color:#fff
        style D  fill:#d97706,stroke:#b45309,color:#fff
        style E  fill:#d97706,stroke:#b45309,color:#fff
        style F  fill:#d97706,stroke:#b45309,color:#fff
        style G  fill:#d97706,stroke:#b45309,color:#fff

        style CACHE   fill:#2563eb,stroke:#1d4ed8,color:#fff
        style RUNTIME fill:#2563eb,stroke:#1d4ed8,color:#fff
        style STATE   fill:#2563eb,stroke:#1d4ed8,color:#fff
        style CONFIG  fill:#2563eb,stroke:#1d4ed8,color:#fff
        style PREF    fill:#7c3aed,stroke:#6d28d9,color:#fff
        style LOG     fill:#2563eb,stroke:#1d4ed8,color:#fff
        style DATA    fill:#2563eb,stroke:#1d4ed8,color:#fff

        style DOC   fill:#16a34a,stroke:#15803d,color:#fff
        style DL    fill:#16a34a,stroke:#15803d,color:#fff
        style PIC   fill:#16a34a,stroke:#15803d,color:#fff
        style VID   fill:#16a34a,stroke:#15803d,color:#fff
        style MUS   fill:#16a34a,stroke:#15803d,color:#fff
        style FONT  fill:#16a34a,stroke:#15803d,color:#fff
        style TMPL  fill:#16a34a,stroke:#15803d,color:#fff
        style PROJ  fill:#16a34a,stroke:#15803d,color:#fff
        style DESK  fill:#16a34a,stroke:#15803d,color:#fff
        style PUB   fill:#16a34a,stroke:#15803d,color:#fff

Data directories
================

Use ``user_data_dir`` and ``site_data_dir`` for persistent application data that the user expects to keep:

- SQLite databases, document stores.
- Downloaded files, media assets.
- User-created content.
- Application state that must survive app updates.

.. code-block:: python

    from platformdirs import user_data_path

    db_path = user_data_path("MyApp") / "app.db"
    downloads_dir = user_data_path("MyApp") / "downloads"

Config directories
==================

Use ``user_config_dir`` and ``site_config_dir`` for configuration files and user preferences:

- Settings files (JSON, TOML, INI, YAML).
- User preferences and options.
- Application themes, keybindings.
- Feature flags and toggles.

.. code-block:: python

    from platformdirs import user_config_path
    import json

    config_file = user_config_path("MyApp") / "settings.json"
    config_file.parent.mkdir(parents=True, exist_ok=True)

    settings = {"theme": "dark", "auto_save": True}
    config_file.write_text(json.dumps(settings))

Cache directories
=================

Use ``user_cache_dir`` and ``site_cache_dir`` for regenerable data that improves performance:

- API response caches.
- Thumbnail images, processed media.
- Compiled templates, bytecode.
- Downloaded package indexes.

Cached data can be safely deleted without losing functionality. Applications should gracefully handle missing cache
directories.

.. code-block:: python

    from platformdirs import user_cache_path

    cache_dir = user_cache_path("MyApp")
    thumbnail_cache = cache_dir / "thumbnails"
    api_cache = cache_dir / "api_responses"

State directories
=================

Use ``user_state_dir`` and ``site_state_dir`` for non-critical runtime state:

- Window positions, sizes.
- Recently opened files, MRU lists.
- Undo/redo history.
- Search history, autocomplete data.

State persists between sessions but is less important than data or config. Loss of state is inconvenient but not
catastrophic.

.. code-block:: python

    from platformdirs import user_state_path
    import json

    state_file = user_state_path("MyApp") / "window_state.json"
    state = {"width": 1024, "height": 768, "maximized": False}
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state))

Log directories
===============

Use ``user_log_dir`` and ``site_log_dir`` for application logs:

- Debug logs, error logs.
- Audit trails, access logs.
- Performance metrics.
- Crash reports.

.. code-block:: python

    import logging
    from platformdirs import user_log_path

    log_file = user_log_path("MyApp") / "app.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

************************
 User media directories
************************

Unlike app dirs (data, config, cache, etc.), media dirs are **not** scoped to the app name. They point to standard
user-facing folders that exist independently of any particular application. Use them when your app needs to read from or
save into a folder the user already expects — not when storing application state.

The distinction matters:

- ``user_data_dir("MyApp")`` → ``~/.local/share/MyApp`` — your app's private storage
- ``user_documents_dir()`` → ``~/Documents`` — the user's document library

On Linux, media dirs are defined by the `XDG user-dirs specification
<https://www.freedesktop.org/wiki/Software/xdg-user-dirs/>`_ and stored in ``~/.config/user-dirs.dirs``. The
``xdg-user-dirs`` tool lets users relocate them. Set the corresponding environment variable (``XDG_DOCUMENTS_DIR``,
``XDG_DOWNLOAD_DIR``, etc.) to override on a per-session basis; like the XDG base directory variables, the value has to
be an absolute path or it is ignored. The ``user-dirs.dirs`` file must be a regular file owned by root or the effective
user, without group or other write permission. Each parent and symlink must belong to root or the effective user.
A group-writable parent such as ``~/.config`` at ``0775`` is allowed. World-writable parents require the sticky bit.
macOS uses the environment variables and otherwise returns the platform default. Windows uses the platform default.

Media and user-facing directories
=================================

Use these when your app saves or opens files the user should see in their own folders:

``user_documents_dir`` (``XDG_DOCUMENTS_DIR``)
    Exported reports, user-authored files. Save here when the file is *for the user*, not the app.

``user_downloads_dir`` (``XDG_DOWNLOAD_DIR``)
    Files fetched from the internet at the user's request.

``user_pictures_dir`` / ``user_videos_dir`` / ``user_music_dir``
    Platform media libraries. Use when importing or exporting to the user's existing collection.

``user_desktop_dir`` (``XDG_DESKTOP_DIR``)
    Shortcut files and launchers. Rarely needed directly in code.

``user_projects_dir`` (``XDG_PROJECTS_DIR``)
    Root directory for the user's coding projects. `Recently added to xdg-user-dirs
    <https://gitlab.freedesktop.org/xdg/xdg-user-dirs/-/commit/217cae71c620ed2b3ed2936256ece68defccc6ab>`_.

``user_publicshare_dir`` (``XDG_PUBLICSHARE_DIR``)
    Files shared with other local accounts. On Windows this is the machine-wide ``C:\Users\Public`` (``%PUBLIC%``), not
    a per-user directory.

.. code-block:: python

    from platformdirs import user_documents_path

    report = user_documents_path() / "report.pdf"

Do not use these to store application state or config — if the file would confuse the user when they browse the folder,
it belongs in ``user_data_dir`` instead.

Templates
=========

``user_templates_dir`` (``XDG_TEMPLATES_DIR``) points to the folder used by file managers for new-file templates. macOS
has no platform-defined templates directory; ``~/Templates`` is returned as a pragmatic fallback.

Fonts
=====

``user_fonts_dir`` points to the per-user font installation directory:

- **Linux**: ``$XDG_DATA_HOME/fonts`` (default ``~/.local/share/fonts``) — derived from ``$XDG_DATA_HOME``, not a
  dedicated env var. See the `XDG Base Directory Specification
  <https://specifications.freedesktop.org/basedir/latest/>`_.
- **macOS**: ``~/Library/Fonts``
- **Windows**: ``%LOCALAPPDATA%\Microsoft\Windows\Fonts`` — the per-user font location added in Windows 10

On Windows, copying a font file there does not make it available to processes started later in the same session. Load it
with `AddFontResourceW <https://learn.microsoft.com/en-us/windows/win32/api/wingdi/nf-wingdi-addfontresourcew>`_, which
adds it for the current session only.

.. code-block:: python

    import shutil
    import sys
    from platformdirs import user_fonts_path

    font_dir = user_fonts_path()
    font_dir.mkdir(parents=True, exist_ok=True)
    font = shutil.copy("MyFont.ttf", font_dir / "MyFont.ttf")
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.gdi32.AddFontResourceW(str(font))

**********************
 Preference directory
**********************

``user_preference_dir`` is meaningful mainly on macOS, where Apple's conventions distinguish two separate locations:

- ``~/Library/Application Support/AppName`` — long-term application data, databases, plug-ins
- ``~/Library/Preferences/AppName`` — user-adjustable preference files (historically ``.plist``)

On Linux and Windows, ``user_preference_dir`` is an alias for ``user_config_dir`` — the XDG and Windows conventions make
no such distinction. On Android, it also aliases ``user_config_dir``. On iOS it aliases ``user_config_dir`` as well,
because Apple reserves ``Library/Preferences`` for ``NSUserDefaults``.

Use ``user_preference_dir`` when you specifically need to follow Apple's `File System Programming Guide
<https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/FileSystemOverview/FileSystemOverview.html>`_
and store preference files in ``~/Library/Preferences``. For most cross-platform applications ``user_config_dir`` is
sufficient.

**************************
 User vs site directories
**************************

Each directory type has both ``user_*`` and ``site_*`` variants serving different purposes.

.. tab-set::

    .. tab-item:: User directories

       User directories (``user_data_dir``, ``user_config_dir``, etc.) are:

       - **Per-user**: Each user on the system has their own separate directory.
       - **Writable**: Normal users can read and write without special permissions.
       - **Isolated**: Changes by one user don't affect others.
       - **Default choice**: Use these unless you specifically need system-wide access.

       .. code-block:: python

          from platformdirs import user_config_path

          # Each user gets their own config
          config = user_config_path("MyApp") / "config.json"

    .. tab-item:: Site directories

       Site directories (``site_data_dir``, ``site_config_dir``, etc.) are:

       - **System-wide**: Shared across all users on the machine.
       - **Read-only for users**: Typically require administrator/root privileges to write.
       - **System defaults**: Store default configurations, shared resources.
       - **Package managers**: Used by system package managers for application data.

       .. code-block:: python

          from platformdirs import site_config_path, user_config_path

          # Check site config first (system defaults), then user config (overrides)
          site_cfg = site_config_path("MyApp") / "defaults.json"
          user_cfg = user_config_path("MyApp") / "config.json"

          if user_cfg.exists():
              config = user_cfg
          elif site_cfg.exists():
              config = site_cfg
          else:
              config = None

**********************
 Platform conventions
**********************

Each operating system has its own conventions for where application data belongs. Understanding these conventions helps
explain why ``platformdirs`` returns different paths on different platforms.

macOS
=====

On macOS, ``platformdirs`` uses the standard Apple ``~/Library`` directories by default. See `Apple's File System
Programming Guide
<https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/FileSystemOverview/FileSystemOverview.html>`_
for background.

On macOS, ``user_data_dir`` and ``user_config_dir`` both resolve to ``~/Library/Application Support/AppName``. If you
need to separate data from config, use subdirectories within that path.

XDG environment variables (``XDG_DATA_HOME``, ``XDG_CONFIG_HOME``, ``XDG_CACHE_HOME``, etc.) are also supported and take
precedence over the macOS defaults when set. This allows users who prefer the XDG layout to override the default
behavior. Both user and site runtime directories check ``XDG_RUNTIME_DIR`` as described under Linux below. Its parents,
including symlink targets, must belong to root or the effective user and cannot be writable by another user
without the sticky bit. Otherwise ``platformdirs`` emits a :class:`~platformdirs.RuntimeDirWarning` and uses the macOS
default.

When Python comes from `Homebrew <https://brew.sh>`_, ``site_data_dir``, ``site_config_dir``, ``site_cache_dir`` and
``site_state_dir`` return a path under the Homebrew prefix, such as ``/opt/homebrew/share/AppName``. With
``multipath=True``, the first three also list the ``/Library`` path after it.

See :class:`platformdirs.macos.MacOS` for the full API reference.

Windows
=======

On Windows, ``platformdirs`` uses the Shell Folder APIs to resolve directories. See `Microsoft's Known Folder
documentation <https://docs.microsoft.com/en-us/windows/win32/shell/known-folders>`_ for background.

Key behaviors:

- ``appauthor`` adds a parent directory: ``AppData\Local\<Author>\<App>``. When ``appauthor`` is ``None`` (the default),
  it falls back to ``appname``, producing a doubled path like ``AppData\Local\MyApp\MyApp``. This follows the Windows
  convention of grouping applications by publisher. If your application does not need an author directory, pass
  ``appauthor=False`` to get ``AppData\Local\MyApp`` instead.
- ``roaming=True`` switches from ``AppData\Local`` to ``AppData\Roaming``, which syncs across machines in a Windows
  domain. Use roaming for user preferences that should follow the user; use local (default) for machine-specific data
  like caches.
- **OPINION**: ``user_cache_dir`` appends ``\Cache``, ``user_log_dir`` appends ``\Logs``

Unlike Linux/macOS where ``XDG_*`` variables are a platform standard, Windows has no built-in convention for overriding
folder locations at the application level. To fill this gap, ``platformdirs`` checks ``WIN_PD_OVERRIDE_*`` environment
variables before querying the Shell Folder APIs. This is useful when large data (ML models, package caches) should live
on a different drive without changing the system-wide ``APPDATA`` / ``LOCALAPPDATA`` variables that other applications
rely on.

The override variable name is ``WIN_PD_OVERRIDE_`` followed by the CSIDL suffix:

.. list-table::
    :widths: 40 60
    :header-rows: 1

    - - Environment variable
      - Overrides
    - - ``WIN_PD_OVERRIDE_APPDATA``
      - Roaming user data (``AppData\Roaming``)
    - - ``WIN_PD_OVERRIDE_LOCAL_APPDATA``
      - Local user data, config, cache, state (``AppData\Local``)
    - - ``WIN_PD_OVERRIDE_COMMON_APPDATA``
      - Site-wide data, config, cache, state (``ProgramData``)
    - - ``WIN_PD_OVERRIDE_PERSONAL``
      - Documents
    - - ``WIN_PD_OVERRIDE_DOWNLOADS``
      - Downloads
    - - ``WIN_PD_OVERRIDE_MYPICTURES``
      - Pictures
    - - ``WIN_PD_OVERRIDE_MYVIDEO``
      - Videos
    - - ``WIN_PD_OVERRIDE_MYMUSIC``
      - Music
    - - ``WIN_PD_OVERRIDE_DESKTOPDIRECTORY``
      - Desktop
    - - ``WIN_PD_OVERRIDE_PROGRAMS``
      - Applications (Start Menu Programs)
    - - ``WIN_PD_OVERRIDE_COMMON_PROGRAMS``
      - Site-wide applications (All Users Start Menu Programs)
    - - ``WIN_PD_OVERRIDE_TEMPLATES``
      - Templates
    - - ``WIN_PD_OVERRIDE_PUBLIC``
      - Public share (``C:\Users\Public``)
    - - ``WIN_PD_OVERRIDE_USER_PROGRAM_FILES``
      - User binaries (``AppData\Local\Programs``)

``platformdirs`` ignores a blank value, a path without both a drive and a root (``\shared``, ``D:appdata``), and a UNC
path missing a server or share name (``\\server``) or using ``.`` or ``..`` for either name. It strips leading
whitespace and trailing ASCII whitespace. Other trailing whitespace, such as a no-break space, can end a folder name.
The path must be absolute before normalization, so ``.\D:\appdata`` is ignored.

When platformdirs falls back to Windows environment variables, the public share, the shared data folder and the shared
Start Menu Programs folder require fully qualified paths.

- For the public share, it uses ``PUBLIC`` or falls back to ``%SystemDrive%\Users\Public``. If ``SystemDrive`` is
  missing or lacks a drive letter followed by a colon, it uses ``C:\Users\Public``.
- For the shared data folder (``site_data_dir`` and the other ``site_*`` directories built on it), it checks
  ``PROGRAMDATA`` and ``ALLUSERSPROFILE`` in that order, then uses ``C:\ProgramData``.
- For shared Start Menu Programs, it appends ``Microsoft\Windows\Start Menu\Programs`` to that same base path.

.. note::

    **Windows Store Python (MSIX)**

    Python installed from the Microsoft Store runs as an MSIX package. Windows redirects the new files and folders this
    Python creates under ``AppData`` to a per-package location, e.g.
    ``AppData\Local\Packages\PythonSoftwareFoundation.Python.3.X_<hash>\LocalCache\Local\...``. Files written into a
    folder that already exists at the real path stay there.

    ``platformdirs`` returns the logical ``AppData`` path, which is correct for code running inside the same package.
    Processes outside the package, such as other applications, do not see the redirected files at the logical path.

    To obtain the real on-disk path for sharing with external processes, call :func:`os.path.realpath` on the path
    **after** the file or directory has been created:

    .. code-block:: python

        import os
        import platformdirs

        data_dir = platformdirs.user_data_dir(
            appname="MyApp", appauthor="Acme", ensure_exists=True
        )
        real_dir = os.path.realpath(data_dir)

    This is a Windows design limitation, not a ``platformdirs`` bug. See `Microsoft's MSIX documentation
    <https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes>`_ for details on
    filesystem virtualization.

See :class:`platformdirs.windows.Windows` for the full API reference.

Linux / Unix
============

On Linux and other Unix-like systems, ``platformdirs`` follows the `XDG Base Directory Specification
<https://specifications.freedesktop.org/basedir/latest/>`_.

XDG environment variables override the defaults:

- ``XDG_DATA_HOME`` (default ``~/.local/share``)
- ``XDG_CONFIG_HOME`` (default ``~/.config``)
- ``XDG_CACHE_HOME`` (default ``~/.cache``)
- ``XDG_STATE_HOME`` (default ``~/.local/state``)
- ``XDG_RUNTIME_DIR`` (default ``/run/user/<uid>``)
- ``XDG_DATA_DIRS`` (default ``/usr/local/share:/usr/share``)
- ``XDG_CONFIG_DIRS`` (default ``/etc/xdg``)

When ``multipath=True``, ``site_data_dir`` and ``site_config_dir`` return each path once, in the order it first
appears in the corresponding ``XDG_*_DIRS`` variable, joined by ``:``.

Writing to ``site_*`` directories typically requires root privileges. Normal users can only read from these locations.
Root can look up an existing service-owned site directory with ``ensure_exists``. To create a directory or place a
file there, root requires every component to be root-owned. Root can use group-writable ancestors such as
``/var/log`` at ``0775``. It requests mode ``0755`` for new site directories, subject to the umask.

For ordinary user directories, the path may pass through a system-owned directory or another account's home. In a
group-writable parent without the sticky bit, entries may belong to the caller, root or the parent's owner. Group
members with write access can replace entries after the check. World-writable directories require the sticky bit.
Shared sticky directories, entries inside them and symlinks must belong to root or the caller.

Root media and font paths use an absolute ``HOME`` when supplied. The account that owns that home controls its contents.

``user_runtime_dir`` uses ``XDG_RUNTIME_DIR`` only if it names a directory, not a symlink, that the effective user owns
with mode ``0700``, as the spec requires. It also rejects any parent owned by neither root nor the effective user, or
one writable by another user through its group or other mode bits without the sticky bit. This includes parents reached
through symlinks. If the override is unset or unusable, ``platformdirs`` warns once per cause and checks
``/run/user/<uid>`` (``/var/run/user/<uid>`` on FreeBSD and NetBSD, ``/tmp/run/user/<uid>`` on OpenBSD).

The last fallback is ``runtime-<uid>`` under a temporary directory. Choose a custom base with ``TMPDIR``, ``TEMP`` or
``TMP``. Python also caches its working-directory fallback in ``tempfile.tempdir``, so setting that value alone cannot
select a custom base. The fallback's parents must pass the runtime checks. A symlink, non-directory or foreign-owned
fallback raises :exc:`PermissionError`. A lookup accepts an existing group-writable fallback, but file searches skip
it until ``ensure_exists`` sets its mode to ``0700``. A world-writable fallback requires this repair even for a lookup.
If Python finds no temporary directory, it raises :exc:`FileNotFoundError`.

``ensure_exists`` and ``place_runtime_file`` create missing runtime directories with mode ``0700`` and check the result.
On Unix, when ``XDG_RUNTIME_DIR`` is set to an absolute path, site lookups and creation use the same checked user
runtime directory. With root redirection, ``site_runtime_dir`` can look up the inherited path. With ``ensure_exists``,
it creates a missing base with mode ``0700`` and raises :exc:`PermissionError` if the base or its parents fail validation.

Runtime file searches skip rejected XDG paths. If the search includes a missing ``XDG_RUNTIME_DIR`` and the user lacks
write or search access to its nearest existing parent, Unix also checks the fallback used by ``place_runtime_file``.
A writable session keeps its own files separate. Root redirection and test isolation search their own directories.

Test suites that turn warnings into errors and run without a login session can silence the warning with
``warnings.filterwarnings("ignore", category=platformdirs.RuntimeDirWarning)``.

.. note::

    **Running as root**

    When ``use_site_for_root=True`` is passed and the process is running as root (effective uid 0), ``user_*_dir``
    calls are redirected to their ``site_*_dir`` equivalents. This is useful for system daemons and installers that
    should write to system-wide directories rather than ``/root/.local/...``. XDG user environment variables (e.g.
    ``XDG_DATA_HOME``) and ``user-dirs.dirs`` are bypassed when the redirect is active, since they are typically
    inherited from the calling user via ``sudo`` and would defeat the purpose. The media and fonts directories, which
    have no site equivalent, use the absolute ``HOME`` or look up root's home in the password database. The parameter
    is accepted on all platforms but only has an effect on Unix.

See :class:`platformdirs.unix.Unix` for the full API reference.

Android
=======

``platformdirs`` treats the process as Android when :func:`sys.getandroidapilevel` exists, or when ``ANDROID_DATA`` is
``/data`` and ``ANDROID_ROOT`` is ``/system``. It then looks for the app's package folder, such as ``/data/user/<user
id>/com.example.app``. With `pyjnius <https://github.com/kivy/pyjnius>`_ it asks the python-for-android activity, or the
service in a service process. Otherwise it searches :data:`sys.path` for a ``<package folder>/files`` entry under
``/data/data``, ``/data/user/<user id>``, the device-protected ``/data/user_de/<user id>``, or an adopted storage volume
in ``/mnt/expand``. If neither finds the folder, ``platformdirs`` uses the Unix backend.

App directories sit in the package folder, and Android removes them when the user uninstalls the app.

``platformdirs`` uses ``pyjnius`` to find the user's ``Documents``, ``Download``, ``Pictures``, ``Movies`` and
``Music`` directories. If ``pyjnius`` is unavailable or Android raises a Java exception, ``platformdirs`` places these
directories under ``/storage/emulated/<user id>``.

Android limits the top-level shared folders an app can create without All Files Access. The desktop, projects, public
share, templates and fonts directories therefore follow the user's ``Documents`` path. For example, if Android reports
``/mnt/shared/Documents``, the desktop path is ``/mnt/shared/Documents/Desktop``. External storage may require
storage permissions. An app needs no storage permissions for its private directories.

**Shell environments**: Android apps like `Termux <https://termux.dev>`_ and Pydroid that function as Linux shells are
detected by the presence of the ``SHELL`` or ``PREFIX`` environment variable. In these environments, ``platformdirs``
uses the Unix/XDG backend instead, including support for ``XDG_*`` environment variables.

See :class:`platformdirs.android.Android` for the full API reference.

iOS
===

On iOS, ``platformdirs`` follows the app container layout from Apple's `File System Programming Guide
<https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/FileSystemOverview/FileSystemOverview.html>`_.
On iOS the home directory is the app's sandbox, so ``~`` is the app's data container and every path stays inside it.

Data, config, state and preferences share ``~/Library/Application Support``. Caches go to ``~/Library/Caches``, which
iOS leaves out of backups, and runtime files go to ``~/tmp``, which the system may purge while the app is not running.
The container has ``Documents`` but no other media folder, so downloads, pictures and the rest are subfolders of
``~/Documents``. An app has no system-wide directories, so each ``site_*_dir`` returns its ``user_*_dir``. ``XDG_*``
environment variables have no effect.

See :class:`platformdirs.ios.IOS` for the full API reference.

*********************
 Real-world examples
*********************

These examples show how popular Python projects use ``platformdirs`` in production. Each example is based on actual code
with links to the source.

Black (code formatter)
======================

`Black <https://github.com/psf/black>`_ uses ``user_cache_path`` to cache formatted files, speeding up repeat runs:

.. code-block:: python

    import os
    from pathlib import Path
    from platformdirs import user_cache_path


    def get_cache_dir() -> Path:
        # Allow customization via environment variable
        default_cache_dir = user_cache_path("black")
        cache_dir = Path(os.environ.get("BLACK_CACHE_DIR", default_cache_dir))
        return cache_dir / __version__


    CACHE_DIR = get_cache_dir()

See `black/cache.py <https://github.com/psf/black/blob/main/src/black/cache.py>`_ for the full implementation.

virtualenv (environment manager)
================================

`virtualenv <https://github.com/pypa/virtualenv>`_ uses ``user_data_dir`` to store application data with fallback to
temp directory if not writable:

.. code-block:: python

    import os
    from platformdirs import user_data_dir


    def get_app_data_dir(env):
        key = "VIRTUALENV_OVERRIDE_APP_DATA"
        if key in env:
            return env[key]
        return user_data_dir(appname="virtualenv", appauthor="pypa")


    folder = get_app_data_dir(os.environ)
    folder = os.path.abspath(folder)

    # Create directory and check writability
    os.makedirs(folder, exist_ok=True)
    if not os.access(folder, os.W_OK):
        # Fallback to temp directory
        folder = tempfile.gettempdir()

See `virtualenv/app_data/__init__.py
<https://github.com/pypa/virtualenv/blob/main/src/virtualenv/app_data/__init__.py>`_ for the full implementation.

Poetry (dependency manager)
===========================

`Poetry <https://github.com/python-poetry/poetry>`_ uses all three directory types with environment variable overrides:

.. code-block:: python

    import os
    from pathlib import Path
    from platformdirs import user_cache_path, user_config_path, user_data_path

    APP_NAME = "pypoetry"

    # Cache directory for downloads and build artifacts
    DEFAULT_CACHE_DIR = user_cache_path(APP_NAME, appauthor=False)

    # Config directory with environment override and roaming enabled
    CONFIG_DIR = Path(
        os.getenv("POETRY_CONFIG_DIR")
        or user_config_path(APP_NAME, appauthor=False, roaming=True)
    )


    # Data directory with environment override
    def data_dir() -> Path:
        if poetry_home := os.getenv("POETRY_HOME"):
            return Path(poetry_home).expanduser()
        return user_data_path(APP_NAME, appauthor=False, roaming=True)

See `poetry/locations.py <https://github.com/python-poetry/poetry/blob/main/src/poetry/locations.py>`_ for the full
implementation.

tox (testing tool)
==================

`tox <https://github.com/tox-dev/tox>`_ uses ``user_config_dir`` for user-level configuration:

.. code-block:: python

    from pathlib import Path
    from platformdirs import user_config_dir

    DEFAULT_CONFIG_FILE = Path(user_config_dir("tox")) / "config.ini"

    # Load config with environment variable override
    config_file = os.getenv("TOX_USER_CONFIG_FILE", DEFAULT_CONFIG_FILE)

See `tox/config/cli/ini.py <https://github.com/tox-dev/tox/blob/main/src/tox/config/cli/ini.py>`_ for the full
implementation.
