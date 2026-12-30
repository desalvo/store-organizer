"""Set a per-process address-space ceiling before exec, outside the threaded parent."""
import os
import sys

if __name__ == "__main__":
    import resource
    limit = int(sys.argv[1]) * 1024**3
    if limit:
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    os.execv(sys.argv[2], sys.argv[2:])  # nosec B606
