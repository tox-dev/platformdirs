On Windows with Python 3.13 or later, let the directories that the ``place_*_file`` methods and ``isolated_dirs()``
under ``ensure_exists`` create inherit their parent's permissions, as the other ``ensure_exists`` directories do. A file
placed by an elevated process could be unreadable to the same user without elevation.
