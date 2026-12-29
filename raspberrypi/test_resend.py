# 서버가 꺼졌다 켜져도 센서 값이 빠지지 않는지, 라즈베리파이 없이 확인하는 테스트
# 가스 값을 1, 2, 3, … 으로 올려서 서버에 어떤 순서로 도착했는지 본다
import os
import runpy
import sys
import time
from unittest.mock import MagicMock

import pytest
import requests

from config import settings
from network import local_store

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sensor_test.py")
UP, DOWN, ERROR = "up", "down", "error 500"


class FakePi:
    """센서와 서버를 흉내 낸다. run()에 적은 서버 상태마다 센서를 한 번씩 읽는다."""

    def __init__(self, monkeypatch):
        self.monkeypatch = monkeypatch
        self.reading  = 0
        self.received = []

        gpio, spidev = MagicMock(), MagicMock()
        gpio.input.return_value = 1
        spidev.SpiDev.return_value.xfer2.side_effect = self.read_adc
        monkeypatch.setitem(sys.modules, "RPi", MagicMock(GPIO=gpio))
        monkeypatch.setitem(sys.modules, "RPi.GPIO", gpio)
        monkeypatch.setitem(sys.modules, "spidev", spidev)
        monkeypatch.setattr(requests, "post", self.post)

    def read_adc(self, request):
        if request[1] == 8 << 4:  # 0번 채널(가스)
            self.reading += 1
            return [0, self.reading >> 8, self.reading & 255]
        return [0, 811 >> 8, 811 & 255]

    def post(self, url, json, timeout):
        if self.server == DOWN:
            raise requests.ConnectionError("서버가 꺼져 있음")
        resp = requests.Response()
        resp.status_code = 500 if self.server == ERROR else 200
        if self.server == UP:
            self.received.append(json["mq2_ao"])
        return resp

    def run(self, *servers):
        states = iter(servers)
        self.server = next(states)

        def sleep(seconds):  # 한 바퀴가 끝날 때마다 불린다
            self.server = next(states, None)
            if self.server is None:
                raise KeyboardInterrupt  # Ctrl+C로 끈 것과 같다

        self.monkeypatch.setattr(time, "sleep", sleep)
        runpy.run_path(SCRIPT)


@pytest.fixture
def pi(monkeypatch, tmp_path):
    monkeypatch.setattr(local_store, "_DB_PATH", str(tmp_path / "unsent.db"))
    return FakePi(monkeypatch)


@pytest.mark.parametrize("failure", [DOWN, ERROR])
def test_unsent_readings_are_sent_later_in_order(pi, failure):
    pi.run(UP, UP, failure, failure, failure, UP, UP)
    assert pi.received == [1, 2, 3, 4, 5, 6, 7]


def test_unsent_readings_survive_a_restart(pi):
    pi.run(DOWN, DOWN, DOWN)
    pi.run(UP, UP)
    assert pi.received == [1, 2, 3, 4, 5]


def test_oldest_readings_are_dropped_when_too_many_wait(pi, monkeypatch):
    monkeypatch.setattr(settings, "MAX_PENDING", 5)
    pi.run(*[DOWN] * 8, UP)
    assert pi.received == [4, 5, 6, 7, 8, 9]


def test_waiting_readings_are_sent_a_few_at_a_time(pi, monkeypatch):
    # 한 번에 다 보내면 그동안 센서를 읽지 못한다
    monkeypatch.setattr(settings, "RESEND_LIMIT", 3)
    pi.run(*[DOWN] * 7, UP)
    assert pi.received == [1, 2, 3]

    pi.run(UP, UP, UP)
    assert pi.received == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]


def test_nothing_is_stored_while_the_server_answers(pi):
    pi.run(UP, UP, UP)
    assert pi.received == [1, 2, 3]

    stored = []
    local_store.resend(stored.append)
    assert stored == []


def test_broken_file_does_not_stop_live_readings(pi):
    with open(local_store._DB_PATH, "w") as f:
        f.write("고장 난 파일" * 100)
    pi.run(UP, DOWN, UP)
    assert pi.received == [1, 3]
