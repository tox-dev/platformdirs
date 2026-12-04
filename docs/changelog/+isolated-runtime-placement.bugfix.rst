Place runtime files inside ``isolated_dirs()`` when a parent of the root is group-writable, such as a project created
with umask ``002``. Placement there uses the same checks as the other ``place_*_file`` methods.
