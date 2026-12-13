On Windows, let the directories the ``place_*_file`` methods create inherit their parent's permissions, as
``ensure_exists`` does. A file placed by an elevated process could be unreadable to the same user without elevation.
