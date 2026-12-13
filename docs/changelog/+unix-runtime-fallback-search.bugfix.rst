On Unix, ``find_runtime_file`` and ``find_runtime_files`` now find files in the fallback directory when permissions
prevent ``place_runtime_file`` from creating a missing ``XDG_RUNTIME_DIR``.
