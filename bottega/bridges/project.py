"""``project`` on the channel: what is read from, and written to, a project folder."""

import json
import os

from PySide6.QtCore import QObject, Slot

from bottega.core import project


class ProjectBridge(QObject):
    @Slot(str, result=str)
    def detect(self, path):
        return json.dumps(project.detect(path))

    @Slot(str, result=str)
    def readRepo(self, path):
        """``{commands, requests}`` or ``""``."""
        found = project.read_repo(path)
        return "" if found is None else json.dumps(found)

    @Slot(str, result=str)
    def openFolder(self, path):
        """Show a folder in the Explorer. Only a folder: a file would be run."""
        if not path or not os.path.isdir(path):
            return "cwd_missing"
        os.startfile(os.path.abspath(path))
        return ""

    @Slot(str, str, result=str)
    def writeRepo(self, path, text):
        return project.write_repo(path, text)


def create(context):
    return ProjectBridge(context.view)
