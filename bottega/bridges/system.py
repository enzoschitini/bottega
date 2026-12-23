"""``system`` on the channel: how busy the computer is, and keeping the screen on."""

import json

from PySide6.QtCore import QObject, Slot

from bottega.core import system


class SystemBridge(QObject):
    def __init__(self, parent=None, *, cpu=None, memory=system.memory_percent, gpu=None,
                 set_state=system.set_execution_state):
        super().__init__(parent)
        self._cpu = cpu or system.Processor()
        self._memory = memory
        self._gpu = gpu or system.Background(system.GpuCounter().sample)
        self._set_state = set_state
        self._awake = False

    @Slot(result=str)
    def stats(self):
        return json.dumps({"cpu": self._cpu.percent(), "mem": self._memory(), "gpu": self._gpu.latest()})

    # Slots run in the interface thread, so the state is always set and cleared by the same one.
    @Slot(bool, result=bool)
    def keepAwake(self, on):
        flags = system.ES_CONTINUOUS
        if on:
            flags |= system.ES_SYSTEM_REQUIRED | system.ES_DISPLAY_REQUIRED
        if self._set_state(flags):
            self._awake = on
        return self._awake

    def release(self):
        """Let the screen turn off again (Windows also does when the process ends)."""
        if self._awake:
            self.keepAwake(False)


def create(context):
    return SystemBridge(context.view)
