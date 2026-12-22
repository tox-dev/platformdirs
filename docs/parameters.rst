#####################
 Parameter reference
#####################

This page documents all parameters accepted by ``platformdirs`` functions and the :class:`~platformdirs.PlatformDirs`
class.

*****************
 Quick reference
*****************

.. list-table::
    :widths: 20 25 15 15
    :header-rows: 1

    - - Parameter
      - Type
      - Default
      - Platform
    - - ``appname``
      - ``str | None``
      - ``None``
      - All
    - - ``appauthor``
      - ``str | Literal[False] | None``
      - ``None``
      - Windows
    - - ``version``
      - ``str | None``
      - ``None``
      - All
    - - ``roaming``
      - ``bool``
      - ``False``
      - Windows
    - - ``multipath``
      - ``bool``
      - ``False``
      - Unix/macOS
    - - ``opinion``
      - ``bool``
      - ``True``
      - All
    - - ``ensure_exists``
      - ``bool``
      - ``False``
      - All
    - - ``use_site_for_root``
      - ``bool``
      - ``False``
      - Unix

*********
 Details
*********

A null byte in ``appname``, ``appauthor`` or ``version`` raises ``ValueError`` on all platforms, both when passed as an
argument and when assigned to an existing instance.

``appname``
===========

The name of your application. Used as a subdirectory in all app-specific paths. When ``None``, the base platform
directory is returned without any app-specific subdirectory.

.. code-block:: pycon

    >>> from platformdirs import user_data_dir
    >>> user_data_dir("SuperApp")
    '/Users/trentm/Library/Application Support/SuperApp'
    >>> user_data_dir()
    '/Users/trentm/Library/Application Support'

**Type**: ``str | None``

**Default**: ``None``

``appauthor``
=============

The app author or distributing organization. On Windows, this adds an additional parent directory above ``appname``:

.. code-block:: pycon

    >>> user_data_dir("SuperApp", "Acme")  # on Windows
    'C:\\Users\\trentm\\AppData\\Local\\Acme\\SuperApp'

When ``None`` (the default), ``appauthor`` falls back to ``appname``, which means the app name appears **twice** in the
path:

.. code-block:: pycon

    >>> user_data_dir("SuperApp")  # on Windows, appauthor defaults to appname
    'C:\\Users\\trentm\\AppData\\Local\\SuperApp\\SuperApp'

Set to ``False`` to suppress the author directory entirely:

.. code-block:: pycon

    >>> user_data_dir("SuperApp", False)  # on Windows
    'C:\\Users\\trentm\\AppData\\Local\\SuperApp'

Only Windows uses ``appauthor`` to build paths.

**Type**: ``str | Literal[False] | None``

**Default**: ``None``

``version``
===========

Appends a version subdirectory. Useful for running multiple app versions side by side:

.. code-block:: pycon

    >>> from platformdirs import PlatformDirs
    >>> dirs = PlatformDirs("SuperApp", "Acme", version="1.0")
    >>> dirs.user_data_dir
    '/Users/trentm/Library/Application Support/SuperApp/1.0'
    >>> dirs.user_cache_dir
    '/Users/trentm/Library/Caches/SuperApp/1.0'

Be wary of using this for configuration files; you will need to handle migrating configuration files between versions
manually. See :ref:`versioned-data-migration` for guidance.

**Type**: ``str | None``

**Default**: ``None``

``roaming``
===========

Windows-only. When ``True``, uses the roaming AppData directory (``CSIDL_APPDATA``) instead of the local one
(``CSIDL_LOCAL_APPDATA``). Roaming profiles sync across machines in a Windows domain.

.. code-block:: pycon

    >>> user_data_dir("SuperApp", "Acme", roaming=True)  # on Windows
    'C:\\Users\\trentm\\AppData\\Roaming\\Acme\\SuperApp'

On non-Windows platforms, this parameter is ignored.

**Type**: ``bool``

**Default**: ``False``

**Platform**: Windows only

``multipath``
=============

On Unix and macOS, ``multipath=True`` makes ``site_data_dir``, ``site_config_dir``, and ``site_applications_dir`` return
all their directories joined by ``os.pathsep`` (``:``). The directories come from ``XDG_DATA_DIRS`` or
``XDG_CONFIG_DIRS`` when set, or from the platform defaults. On macOS with Homebrew Python, ``site_cache_dir`` also
joins the Homebrew and system cache directories. If a directory occurs more than once, only its first spelling appears.

.. code-block:: pycon

    >>> from platformdirs import site_data_dir
    >>> site_data_dir("SuperApp", multipath=True)  # on Linux
    '/usr/local/share/SuperApp:/usr/share/SuperApp'

The ``*_path`` properties return only the first directory. To get each user and site directory as its own path,
iterate the :meth:`~platformdirs.api.PlatformDirsABC.iter_data_paths`,
:meth:`~platformdirs.api.PlatformDirsABC.iter_config_paths` or
:meth:`~platformdirs.api.PlatformDirsABC.iter_cache_paths` method of a ``PlatformDirs`` instance; they ignore
``multipath``.

With ``multipath=True``, an ``appname`` or ``version`` that contains ``os.pathsep`` makes ``site_data_dir``,
``site_config_dir`` and, on macOS, ``site_cache_dir`` raise :class:`ValueError`, even when they return one directory,
since a caller splitting the result on ``os.pathsep`` would read it as two. The ``*_path`` properties and
``site_applications_dir`` keep such names.

**Type**: ``bool``

**Default**: ``False``

**Platform**: Unix/macOS only

``opinion``
===========

When ``True`` (the default), certain directories get an opinionated subdirectory. For example, on Windows the cache
directory includes a ``Cache`` subdirectory, and the log directory includes ``Logs``. On Linux, the log directory
appends ``/log``. Set to ``False`` to suppress this:

.. code-block:: pycon

    >>> user_cache_dir("SuperApp", "Acme")  # on Windows, opinion=True
    'C:\\Users\\trentm\\AppData\\Local\\Acme\\SuperApp\\Cache'
    >>> user_cache_dir("SuperApp", "Acme", opinion=False)  # on Windows
    'C:\\Users\\trentm\\AppData\\Local\\Acme\\SuperApp'

**Type**: ``bool``

**Default**: ``True``

``ensure_exists``
=================

When ``True``, platformdirs creates the directory a property returns, with any missing parents, each time you read it.
Defaults to ``False``.

This applies to the data, config, cache, state, log, runtime and preference directories, user and site alike.
platformdirs creates a media directory such as ``user_documents_dir`` only when the user set it through an ``XDG_*_DIR``
variable or ``user-dirs.dirs``. It returns the symlink unchanged when the target is missing or its parent directories
cannot be searched. It raises ``FileExistsError`` when the path is a regular file or a symlink to one. It never creates
defaults such as ``~/Documents``, or the fonts, bin and applications directories, because the desktop session or
the system owns them. On Android the applications directory is the data directory, so platformdirs creates it too. The
module-level media functions, such as
:func:`~platformdirs.user_documents_path`, take it as a keyword-only argument.

On Unix, macOS, iOS and Android, platformdirs creates the user directories and each missing parent with mode ``0700``,
as the `XDG Base Directory Specification <https://specifications.freedesktop.org/basedir/latest/>`_ asks. Configured
media directories use mode ``0775`` before the umask. Unix site directories use ``0755`` for root and the default
directory mode for other callers, subject to the umask. Existing directories keep their permissions, except for the Unix
temporary runtime fallback, which ``ensure_exists`` sets to ``0700``.

Without a resolvable home directory, ``ensure_exists`` raises ``RuntimeError`` for a path that would start with ``~``.

On macOS every user can write to ``/Library/Caches``, the base of ``site_cache_dir``, so ``ensure_exists`` checks
``/Library/Caches/$appname`` before creating anything below it. It raises :exc:`PermissionError` if that entry is a
symlink, not a directory, or owned by a user other than root and the current one. On Windows every user can create
folders in ``C:\ProgramData``, and platformdirs does not check who created an existing site directory there.

.. code-block:: python

    from platformdirs import PlatformDirs

    dirs = PlatformDirs("SuperApp", "Acme", ensure_exists=True)
    dirs.user_cache_dir  # directory is created if it does not exist

**Type**: ``bool``

**Default**: ``False``

**See also**: :ref:`creating-directories-safely` for manual directory creation patterns.

``use_site_for_root``
=====================

Unix-only. When ``True``, redirects ``user_*_dir`` calls to their ``site_*_dir`` equivalents when running as root
(effective uid 0). Defaults to ``False`` for backwards compatibility.

When enabled, XDG user environment variables (e.g., ``XDG_DATA_HOME``) are bypassed for the redirected directories. This
is useful for system services running as root that should use system-wide directories rather than root's home directory.
The media and fonts directories have no site equivalent, so they ignore ``XDG_*_DIR``, ``user-dirs.dirs`` and
``XDG_DATA_HOME`` and return their default under the absolute ``HOME``, or root's password database home if ``HOME``
is unset, empty or relative, without creating it.
The module-level media and fonts functions, such as :func:`~platformdirs.user_documents_path`, take it as a
keyword-only argument.

.. code-block:: python

    from platformdirs import PlatformDirs

    dirs = PlatformDirs("SuperApp", use_site_for_root=True)
    # When running as root, user_data_dir returns the site_data_dir path
    dirs.user_data_dir  # Returns site directory instead of /root/.local/share/SuperApp

**Type**: ``bool``

**Default**: ``False``

**Platform**: Unix only

.. _xdg-env-vars:

***************************
 XDG environment variables
***************************

On Linux, ``platformdirs`` follows the `XDG Base Directory Specification
<https://specifications.freedesktop.org/basedir/latest/>`_. Environment variables like ``XDG_DATA_HOME``,
``XDG_CONFIG_HOME``, ``XDG_CACHE_HOME``, and ``XDG_STATE_HOME`` override the default directories when set.

On macOS, the same XDG environment variables are also supported and take precedence over the default macOS directories:

.. code-block:: pycon

    >>> import os
    >>> os.environ["XDG_CONFIG_HOME"] = "/Users/trentm/.config"
    >>> user_config_dir("SuperApp")
    '/Users/trentm/.config/SuperApp'

Supported XDG variables:

- ``XDG_DATA_HOME`` - user data directory.
- ``XDG_CONFIG_HOME`` - user config directory.
- ``XDG_CACHE_HOME`` - user cache directory.
- ``XDG_STATE_HOME`` - user state directory.
- ``XDG_DATA_DIRS`` - system data directories (colon-separated).
- ``XDG_CONFIG_DIRS`` - system config directories (colon-separated).
- ``XDG_RUNTIME_DIR`` - user runtime directory.

XDG values must be absolute paths. ``platformdirs`` keeps whitespace in accepted values, so a trailing space or tab is
part of the directory name. A value with whitespace before the initial ``/`` is relative and ignored.

On Unix, macOS and iOS the home directory comes from ``HOME``, or from the password database when ``HOME`` is unset,
empty or relative. Without an absolute home from either, a directory under the home raises ``RuntimeError``, while site
directories and absolute XDG values still resolve.

**Windows environment variable overrides**: On Windows, ``WIN_PD_OVERRIDE_*`` environment variables can override default
paths. See the :ref:`explanation:Windows` section for details.

*************************
 Directories not covered
*************************

``platformdirs`` does not provide a property for the user's **home directory**. Use :meth:`pathlib.Path.home` or
:func:`os.path.expanduser` from the standard library instead:

.. code-block:: pycon

    >>> from pathlib import Path
    >>> Path.home()
    PosixPath('/Users/trentm')
