Fall back to ``%SystemDrive%\Users\Public`` for ``CSIDL_PUBLIC`` when ``PUBLIC`` is unset or empty, the default Windows
documents for this machine-wide folder, instead of the parent of the user's home, which gave a path under the current
working directory for an empty or relative home and a wrong one for a home on a network drive.
