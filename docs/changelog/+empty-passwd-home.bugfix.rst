Raise ``RuntimeError`` on Unix, macOS and iOS when the password database home directory is empty and ``HOME`` is unset,
empty or relative, instead of rooting user directories at ``/``.
