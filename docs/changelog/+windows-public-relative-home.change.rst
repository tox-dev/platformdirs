``CSIDL_PUBLIC`` now falls back to ``%SystemDrive%\Users\Public`` when ``PUBLIC`` is unset or empty, the default Windows
documents for this machine-wide folder, instead of the parent of the user's home. A home on another drive, such as a
network drive, no longer moves this folder there, and an empty or relative home no longer puts it under the working
directory.
