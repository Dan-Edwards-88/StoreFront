"""Custom storage backends.

``OverwriteStorage`` deletes an existing file with the same path so a
save replaces the asset (handy for ``<slug>/logo.png`` without versions).
"""

import os
from django.core.files.storage import FileSystemStorage


class OverwriteStorage(FileSystemStorage):
    """Storage that overwrites existing files silently."""

    def get_available_name(self, name, max_length=None):
        """Return the name after deleting any existing file."""
        if self.exists(name):
            os.remove(os.path.join(self.location, name))
        return name
