# 센서 없이 서버를 확인하는 테스트
# 평소 값과 이상한 값을 흉내 내어 보내고, 저장과 경고가 맞는지 본다
import importlib
import sqlite3
import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta

import pytest

# 가스 값은 docs/architecture.md의 실측 기준값이다.
# 불꽃을 댔을 때의 값은 기록이 없어서, 평소보다 많이 낮은 값으로 정했다.
NORMAL = (12, 811)
GAS    = (900, 811)
FLAME  = (12, 300)


def start_server():
    # app.py는 모델과 임계값을 전역 변수에 둔다. 새로 불러오면 서버를 껐다 켠 것과 같다.
    sys.modules.pop('app', None)
    return importlib.import_module('app')


@pytest.fixture
def server(tmp_path, monkeypatch):
    # 테스트끼리 섞이지 않게 매번 빈 DB로 시작한다
    monkeypatch.setenv('FIRE_DB_PATH', str(tmp_path / 'warehouse-server' / 'sensor.db'))
    monkeypatch.delenv('FIRE_ADMIN_TOKEN', raising=False)
    return start_server()


def send(server, values, ts='2026-06-15T14:00:00+09:00'):
    mq2_ao, flame_ao = values
    res = server.app.test_client().post(
        '/api/event', json={'ts': ts, 'mq2_ao': mq2_ao, 'flame_ao': flame_ao})
    assert res.status_code == 200
    return res.get_json(force=True)['status']


def get(server, path):
    res = server.app.test_client().get(path)
    assert res.status_code == 200
    return res.get_json()


def train(server):
    for _ in range(10):
        send(server, NORMAL)


def alert_types(server):
    return [a['type'] for a in get(server, '/api/alerts')]


@contextmanager
def busy_db(server, monkeypatch):
    # 다른 연결이 DB를 읽는 중이라 저장이 실패하는 상황. 원래 5초를 기다리지만 여기서는 바로 포기한다
    connect = sqlite3.connect
    reader = connect(server.DB_PATH)
    reader.execute('BEGIN')
    reader.execute('SELECT * FROM readings').fetchone()
    with monkeypatch.context() as m:
        m.setattr(sqlite3, 'connect', lambda path: connect(path, timeout=0))
        yield
    reader.close()


# ── 저장 ───────────────────────────────────────────────────────────
def test_db_folder_is_created_on_first_start(server, tmp_path):
    assert (tmp_path / 'warehouse-server' / 'sensor.db').exists()


def test_reading_is_saved(server):
    send(server, (12, 811), ts='2026-06-15T14:00:00+09:00')
    send(server, (13, 810), ts='2026-06-15T14:00:02+09:00')

    latest = get(server, '/api/latest')
    assert (latest['ts'], latest['mq2_ao'], latest['flame_ao'], latest['anomaly']) == \
        ('2026-06-15T14:00:02+09:00', 13, 810, 0)
    # 최근 값이 먼저 나온다
    assert [r['mq2_ao'] for r in get(server, '/api/readings')] == [13, 12]


# ── 학습과 임계값 ──────────────────────────────────────────────────
def test_thresholds_are_two_sigma_from_the_mean(server):
    # 가스는 평균 20에 표준편차 10, 불꽃은 평균 810에 표준편차 20이 되는 값
    for i in range(10):
        send(server, (10, 790) if i % 2 else (30, 830))

    status = get(server, '/api/ai/status')
    assert status['model_ready'] is True
    assert status['mq2_ao_threshold'] == 40     # 20 + 2 * 10
    assert status['flame_ao_threshold'] == 770  # 810 - 2 * 20


def test_thresholds_keep_a_margin_of_10(server):
    # 값이 모두 같으면 표준편차가 0이라 평균에서 10만큼 띄운다
    train(server)

    status = get(server, '/api/ai/status')
    assert status['mq2_ao_threshold'] == 22
    assert status['flame_ao_threshold'] == 801


def test_trains_when_10_readings_have_arrived(server):
    for _ in range(9):
        send(server, NORMAL)
    assert get(server, '/api/ai/status')['model_ready'] is False

    send(server, NORMAL)
    assert get(server, '/api/ai/status')['model_ready'] is True
    assert send(server, GAS) == 'anomaly'


def test_restart_trains_from_saved_readings(server):
    train(server)
    server = start_server()
    assert send(server, GAS) == 'anomaly'
    assert alert_types(server) == ['ANOMALY_GAS']


def test_restart_during_a_fire_does_not_learn_it_as_normal(server):
    train(server)
    for _ in range(15):
        send(server, FLAME)

    server = start_server()
    assert get(server, '/api/ai/status')['flame_ao_threshold'] == 801
    assert send(server, FLAME) == 'anomaly'


def test_restart_with_too_few_readings_waits_for_more(server):
    for _ in range(5):
        send(server, NORMAL)
    server = start_server()
    assert get(server, '/api/ai/status')['model_ready'] is False

    for _ in range(5):
        send(server, NORMAL)
    assert get(server, '/api/ai/status')['model_ready'] is True


def test_retrain_api_accepts_a_new_normal_level(server):
    # 불꽃 센서의 평소 값이 811에서 700으로 바뀌면 계속 경고가 난다
    train(server)
    for _ in range(10):
        assert send(server, (12, 700)) == 'anomaly'

    # 사람이 재학습을 누르면 바뀐 값을 정상으로 받아들인다
    server.app.test_client().post('/api/ai/retrain')
    deadline = time.time() + 30  # 학습은 다른 스레드에서 돈다
    while not get(server, '/api/ai/status')['model_ready']:
        assert time.time() < deadline, '30초 안에 학습이 끝나지 않았다'
        time.sleep(0.05)
    assert get(server, '/api/ai/status')['flame_ao_threshold'] == 690
    assert send(server, (12, 700)) == 'ok'


def test_old_model_is_used_until_training_has_finished(server, monkeypatch):
    from sklearn.ensemble import IsolationForest
    train(server)
    fit, started, finish = IsolationForest.fit, threading.Event(), threading.Event()

    def slow_fit(self, X):  # 시험하는 동안 학습이 끝나지 않게 붙잡아 둔다
        started.set()
        finish.wait(10)
        return fit(self, X)

    monkeypatch.setattr(IsolationForest, 'fit', slow_fit)
    training = threading.Thread(target=server.train_model)
    training.start()
    started.wait(10)
    try:
        assert send(server, GAS) == 'anomaly'
    finally:
        finish.set()
        training.join()


def test_old_model_is_used_after_retrain_is_requested(server, monkeypatch):
    train(server)
    monkeypatch.setattr(server, 'train_model', lambda: None)  # 재학습이 아직 끝나지 않은 때
    server.app.test_client().post('/api/ai/retrain')

    assert send(server, GAS) == 'anomaly'
    assert alert_types(server) == ['ANOMALY_GAS']


# ── 경고 ───────────────────────────────────────────────────────────
def test_no_alert_before_training(server):
    assert send(server, (900, 100)) == 'ok'
    assert alert_types(server) == []


def test_normal_readings_do_not_alert(server):
    train(server)
    for values in [(10, 810), (15, 812), (11, 811), (14, 810), (12, 812)]:
        assert send(server, values) == 'ok'
    assert alert_types(server) == []


@pytest.mark.parametrize('values, alert_type', [
    (GAS,   'ANOMALY_GAS'),
    (FLAME, 'ANOMALY_FLAME'),
])
def test_abnormal_reading_alerts(server, values, alert_type):
    train(server)
    assert send(server, values, ts='2026-06-15T14:05:00+09:00') == 'anomaly'

    alert = get(server, '/api/alerts')[0]
    assert (alert['type'], alert['ts']) == (alert_type, '2026-06-15T14:05:00+09:00')
    assert (alert['mq2_ao'], alert['flame_ao']) == values
    assert get(server, '/api/latest')['anomaly'] == 1


def test_gas_and_flame_together_make_two_alerts(server):
    train(server)
    send(server, (900, 300))
    assert sorted(alert_types(server)) == ['ANOMALY_FLAME', 'ANOMALY_GAS']


def test_model_only_anomaly_is_recorded(server, monkeypatch):
    # 임계값은 넘지 않았는데 모델이 이상하다고 답한 경우
    train(server)
    monkeypatch.setattr(server, 'predict_anomaly', lambda features: True)
    assert send(server, NORMAL) == 'anomaly'
    assert alert_types(server) == ['ANOMALY']


def test_same_alert_is_not_repeated_for_10_seconds(server):
    train(server)
    send(server, GAS)
    assert send(server, GAS) == 'anomaly'
    assert alert_types(server) == ['ANOMALY_GAS']

    server.LAST_ALERT_TS['gas'] -= 10  # 10초가 지난 것으로 친다
    send(server, GAS)
    assert alert_types(server) == ['ANOMALY_GAS', 'ANOMALY_GAS']


def test_alerts_from_an_outage_are_all_recorded(server):
    # 끊긴 동안 5분 간격으로 가스가 두 번 감지됐고, 다시 연결되자 라즈베리파이가 한꺼번에 보낸 경우
    train(server)
    send(server, GAS,    ts='2026-06-15T14:00:00+09:00')
    send(server, GAS,    ts='2026-06-15T14:00:02+09:00')
    send(server, NORMAL, ts='2026-06-15T14:00:04+09:00')
    send(server, GAS,    ts='2026-06-15T14:05:00+09:00')
    assert [a['ts'] for a in get(server, '/api/alerts')] == \
        ['2026-06-15T14:05:00+09:00', '2026-06-15T14:00:00+09:00']


@pytest.mark.parametrize('ts', ['2026-06-15T13:00:00+09:00', '형식이 다른 시각'])
def test_a_wrong_clock_does_not_silence_alerts(server, ts):
    # 앞서 가던 라즈베리파이 시계가 한 시간 뒤로 맞춰지거나, 시각을 읽을 수 없는 경우
    train(server)
    send(server, GAS, ts='2026-06-15T14:00:00+09:00')
    send(server, GAS, ts=ts)
    assert len(alert_types(server)) == 2


@pytest.mark.parametrize('broken', [
    (None, 811), ('abc', 811), (float('nan'), 811), (12, None),
])
def test_a_broken_reading_does_not_stop_alerts(server, broken):
    for values in [NORMAL] * 4 + [broken] + [NORMAL] * 6:
        send(server, values)
    assert send(server, GAS) == 'anomaly'

    server = start_server()  # 숫자가 아닌 값이 DB에 남아 있어도 다시 학습한다
    assert send(server, FLAME) == 'anomaly'
    assert alert_types(server) == ['ANOMALY_FLAME', 'ANOMALY_GAS']


@pytest.mark.parametrize('broken', [None, 'abc', float('nan'), [1]])
def test_the_other_sensor_still_alerts_when_one_is_broken(server, broken):
    train(server)
    assert send(server, (broken, 300)) == 'anomaly'
    assert send(server, (900, broken)) == 'anomaly'
    assert alert_types(server) == ['ANOMALY_GAS', 'ANOMALY_FLAME']
    assert server.app.test_client().get('/dashboard').status_code == 200


def test_a_value_out_of_range_does_not_hide_the_alerts(server):
    # 무한대는 JSON으로 읽을 수 없어서, 그대로 저장하면 앱이 경고 이력을 받지 못한다
    train(server)
    assert send(server, (float('inf'), 811)) == 'anomaly'
    alert = get(server, '/api/alerts')[0]
    assert (alert['type'], alert['mq2_ao']) == ('ANOMALY_GAS', 1023)


def test_alert_is_recorded_when_a_failed_reading_is_sent_again(server, monkeypatch):
    train(server)
    reading = {'ts': '2026-06-15T14:00:00+09:00', 'mq2_ao': 900, 'flame_ao': 811}
    with busy_db(server, monkeypatch):
        assert server.app.test_client().post('/api/event', json=reading).status_code == 500
    assert alert_types(server) == []

    send(server, GAS, ts=reading['ts'])  # 라즈베리파이는 실패한 값을 그대로 다시 보낸다
    assert alert_types(server) == ['ANOMALY_GAS']


# ── 상태 확인 ──────────────────────────────────────────────────────
def test_health_before_and_after_the_first_reading(server):
    assert get(server, '/health') == \
        {'db_ok': True, 'last_received_at': None, 'data_stopped': True}

    send(server, NORMAL)
    assert get(server, '/health') == {
        'db_ok': True,
        'last_received_at': get(server, '/api/latest')['received_at'],
        'data_stopped': False,
    }


@pytest.mark.parametrize('seconds, stopped', [(8, False), (12, True)])
def test_health_tells_when_readings_have_stopped(server, seconds, stopped):
    send(server, NORMAL)
    received_at = datetime.now(server.KST) - timedelta(seconds=seconds)
    with server.get_db() as conn:
        conn.execute('UPDATE readings SET received_at = ?',
                     (received_at.strftime('%Y-%m-%d %H:%M:%S'),))
    assert get(server, '/health')['data_stopped'] is stopped


def test_health_is_503_when_the_db_cannot_be_read(server, tmp_path):
    server.DB_PATH = str(tmp_path / 'missing' / 'sensor.db')
    res = server.app.test_client().get('/health')
    assert res.status_code == 503
    assert res.get_json() == {'db_ok': False, 'last_received_at': None, 'data_stopped': None}


# ── 관리자 토큰 ────────────────────────────────────────────────────
@pytest.mark.parametrize('path', ['/api/ai/retrain', '/api/ai/reset'])
def test_admin_token_protects_retrain_and_reset(server, monkeypatch, path):
    train(server)
    monkeypatch.setenv('FIRE_ADMIN_TOKEN', 'test-token')
    server = start_server()
    post = server.app.test_client().post

    for headers in [{}, {'Authorization': 'Bearer wrong'}, {'Authorization': 'test-token'}]:
        assert post(path, headers=headers).status_code == 401
    # 막힌 요청은 데이터와 모델을 건드리지 않는다
    assert len(get(server, '/api/readings')) == 10
    assert get(server, '/api/ai/status')['model_ready'] is True

    assert post(path, headers={'Authorization': 'Bearer test-token'}).status_code == 200


def test_admin_token_is_not_needed_for_readings(server, monkeypatch):
    monkeypatch.setenv('FIRE_ADMIN_TOKEN', 'test-token')
    server = start_server()
    assert send(server, NORMAL) == 'ok'
    assert get(server, '/api/latest')['mq2_ao'] == 12


# ── 초기화와 웹 화면 ───────────────────────────────────────────────
def test_reset_api_clears_data_and_model(server):
    train(server)
    send(server, GAS)
    server.app.test_client().post('/api/ai/reset')

    assert get(server, '/api/readings') == []
    assert get(server, '/api/alerts') == []
    status = get(server, '/api/ai/status')
    assert status['model_ready'] is False
    assert (status['mq2_ao_threshold'], status['flame_ao_threshold']) == (300, 500)


def test_failed_reset_keeps_the_model(server, monkeypatch):
    train(server)
    with busy_db(server, monkeypatch):
        assert server.app.test_client().post('/api/ai/reset').status_code == 500

    assert len(get(server, '/api/readings')) == 10
    assert send(server, FLAME) == 'anomaly'
    assert get(server, '/api/ai/status')['flame_ao_threshold'] == 801


def test_dashboard_opens_with_and_without_data(server):
    client = server.app.test_client()
    assert '경고 없음' in client.get('/dashboard').get_data(as_text=True)

    train(server)
    send(server, GAS)
    assert 'ANOMALY_GAS' in client.get('/dashboard').get_data(as_text=True)
