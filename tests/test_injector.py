"""Черга замін: порядок натискань не має ламатися, хоч би як швидко людина друкувала."""
import threading
import time

from oykey.core.injector import Injector


def wait(injector):
    end = time.time() + 3
    while injector.active and time.time() < end:
        time.sleep(0.001)
    assert not injector.active


def test_keys_wait_for_the_running_job():
    out = []

    def perform(job):
        for ch in job:
            out.append(ch)
            time.sleep(0.002)

    inj = Injector(perform, out.append)
    inj.start()
    assert not inj.hold("a")                    # заміни немає: клавіша йде далі сама
    inj.submit("12345")
    for ch in "bcd":
        assert inj.hold(ch)
    wait(inj)
    assert "".join(out) == "12345bcd"


def test_replayed_key_may_start_the_next_job():
    out = []
    inj = Injector(lambda job: out.append(job), lambda k: (out.append(k), k == "!" and inj.submit("JOB")))
    inj.start()
    inj.submit("first")
    for k in "a!bc":
        inj.hold(k)
    wait(inj)
    assert out == ["first", "a", "!", "JOB", "b", "c"]


def test_error_does_not_freeze_the_keyboard():
    errors, out = [], []

    def perform(job):
        raise OSError

    inj = Injector(perform, out.append, errors.append)
    inj.start()
    inj.submit("x")
    inj.hold("a")
    wait(inj)
    assert len(errors) == 1 and set(out) <= {"a"} and not inj.hold("b")


def test_stuck_job_lets_keys_through(monkeypatch):
    monkeypatch.setattr("oykey.core.injector.STUCK", 0.02)
    gate = threading.Event()
    inj = Injector(lambda job: gate.wait(2), print)
    inj.start()
    inj.submit("x")
    time.sleep(0.05)
    assert not inj.hold("a")
    gate.set()
    wait(inj)
