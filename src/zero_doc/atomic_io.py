"""Exclusive publication shared by document and JSON-report writers."""
import os
from pathlib import Path
import tempfile


def publish_file(output, writer):
    """Run writer(temp_path), flush and publish without overwriting any existing path."""
    output = Path(output)
    if os.path.lexists(output):
        raise FileExistsError(f'Output already exists: {output}')
    fd, name = tempfile.mkstemp(prefix='.zero-doc-', suffix=output.suffix, dir=output.parent)
    os.close(fd)
    temporary = Path(name)
    try:
        writer(temporary)
        with temporary.open('rb+') as stream:
            os.fsync(stream.fileno())
        # Same directory/filesystem; atomic exclusive creation also closes race windows.
        os.link(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)


def publish_bytes(output, data):
    if not isinstance(data, bytes):
        raise TypeError('publish_bytes requires serialized bytes')
    publish_file(output, lambda temporary: temporary.write_bytes(data))
