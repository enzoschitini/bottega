"""``system``: processor, memory and graphics use, and keeping the screen on."""

import json
import threading

import pytest

from bottega.bridges.system import SystemBridge
from bottega.core import system
from helpers import wait_until

LUID = "luid_0x00000000_0x0000D1E5_phys_0"


def test_processor_use_is_the_share_of_time_not_idle():
    # (idle, kernel, user): the kernel time includes the idle time
    times = iter([(100, 200, 100), (175, 300, 200), (175, 300, 200), None])
    cpu = system.Processor(lambda: next(times))
    assert cpu.percent() is None  # nothing to compare the first sample with
    assert cpu.percent() == 62  # 200 of time, 75 of it idle
    assert cpu.percent() is None  # no time has passed
    assert cpu.percent() is None  # Windows did not answer


def test_graphics_use_is_that_of_the_busiest_engine_of_any_adapter():
    values = [
        (f"pid_1_{LUID}_eng_0_engtype_3D", 20.0),
        (f"pid_2_{LUID}_eng_0_engtype_3D", 25.4),
        (f"pid_1_{LUID}_eng_1_engtype_Copy", 30.0),
        ("pid_1_luid_0x00000000_0x0000AAAA_phys_0_eng_0_engtype_3D", 40.0),
        ("something else", 99.0),
    ]
    assert system.busiest_engine(values) == 45
    assert system.busiest_engine([(f"pid_{n}_{LUID}_eng_0_engtype_3D", 80.0) for n in range(2)]) == 100
    assert system.busiest_engine([]) is None


def test_the_real_readings_are_percentages():
    memory = system.memory_percent()
    assert 0 < memory <= 100
    cpu = system.Processor()
    cpu.percent()
    assert wait_until(lambda: (cpu.percent() or 0) >= 0, 2)


def test_the_real_graphics_counter_answers_without_failing():
    counter = system.GpuCounter()
    counter.sample()
    wait_until(lambda: False, 0.2)
    value = counter.sample()
    assert value is None or 0 <= value <= 100


class FakeGpu:
    def __init__(self):
        self.gate, self.calls, self.value = threading.Event(), 0, 7

    def sample(self):
        self.calls += 1
        self.gate.wait(5)
        return self.value


def test_the_graphics_card_is_read_without_making_the_caller_wait():
    gpu = FakeGpu()
    background = system.Background(gpu.sample)
    assert background.latest() is None and background.latest() is None  # still reading
    gpu.gate.set()
    assert wait_until(lambda: background.latest() == 7, 2)


def test_a_graphics_reading_that_fails_is_unknown():
    def broken():
        raise OSError("no counter")

    background = system.Background(broken)
    background.latest()
    assert wait_until(lambda: not background.busy, 2)
    assert background.latest() is None


class Constant:
    def __init__(self, value):
        self.percent = self.latest = lambda: value


class FakeState(list):
    answer = 0x80000000

    def __call__(self, flags):
        self.append(flags)
        return self.answer


ON = system.ES_CONTINUOUS | system.ES_SYSTEM_REQUIRED | system.ES_DISPLAY_REQUIRED


@pytest.fixture
def state():
    return FakeState()


@pytest.fixture
def bridge(qtbot, state):
    return SystemBridge(cpu=Constant(12), memory=lambda: 34, gpu=Constant(None), set_state=state)


def test_stats_are_given_as_json(bridge):
    assert json.loads(bridge.stats()) == {"cpu": 12, "mem": 34, "gpu": None}


def test_keeping_the_screen_on_and_letting_it_go(bridge, state):
    assert bridge.keepAwake(True) is True
    assert bridge.keepAwake(False) is False
    assert state == [ON, system.ES_CONTINUOUS]


def test_a_refusal_of_windows_is_reported(bridge, state):
    state.answer = 0
    assert bridge.keepAwake(True) is False


def test_release_lets_the_screen_go_only_if_it_was_held(bridge, state):
    bridge.release()
    assert state == []
    bridge.keepAwake(True)
    bridge.release()
    bridge.release()
    assert state == [ON, system.ES_CONTINUOUS]


def test_the_interface_can_ask(page, js):
    page.bridges["system"]._set_state = FakeState()  # the computer's state is left alone
    assert js("api.system.keepAwake(true)") is True
    stats = js("api.system.stats()")
    assert set(stats) == {"cpu", "mem", "gpu"} and 0 < stats["mem"] <= 100
