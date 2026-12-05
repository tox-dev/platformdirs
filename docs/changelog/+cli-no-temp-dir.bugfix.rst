Keep ``python -m platformdirs`` reporting when Unix finds no usable temporary directory for the runtime fallback, such
as on a read-only file system, instead of stopping with a ``FileNotFoundError`` traceback.
