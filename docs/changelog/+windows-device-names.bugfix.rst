Reject Windows device names such as ``NUL`` in the ``place_*_file`` and ``find_*_file`` methods, where the path is the
device itself and a write to it is silently discarded.
