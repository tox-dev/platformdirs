On Windows, ``place_*_file`` raises ``ValueError`` for device names such as ``NUL``, which discards writes.
``find_*_file`` and ``find_*_files`` treat those names as missing.
