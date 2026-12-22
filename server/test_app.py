# 센서 없이 서버를 확인하는 테스트
# 평소 값과 이상한 값을 흉내 내어 보내고, 저장과 경고가 맞는지 본다
import importlib
import sys
import time

import pytest

# 가스 값은 docs/architecture.md의 실측 기준값이다.
# 불꽃을 댔을 때의 값은 기록이 없어서, 평소보다 많이 낮은 값으로 정했다.
NORMAL = (12, 811)
GAS    = (900, 811)
FLAME  = (12, 300)


@pytest.fixture
def server(tmp_path, monkeypatch):
    # app.py는 모델과 임계값을 전역 변수에 둔다.
    # 테스트끼리 섞이지 않게, 매번 빈 DB로 새로 불러와 서버를 처음 켠 상태로 만든다.
    monkeypatch.setenv('FIRE_DB_PATH', str(tmp_path / 'warehouse-server' / 'sensor.db'))
    sys.modules.pop('app', None)
    return importlib.import_module('app')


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
    for _ in range(server.MIN_TRAIN_ROWS):
        send(server, NORMAL)
    server.train_model()


def alert_types(server):
    return [a['type'] for a in get(server, '/api/alerts')]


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
    server.train_model()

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


def test_model_needs_10_readings(server):
    for _ in range(9):
        send(server, NORMAL)
    server.train_model()
    assert get(server, '/api/ai/status')['model_ready'] is False


def test_retrain_api(server):
    for _ in range(10):
        send(server, NORMAL)
    server.app.test_client().post('/api/ai/retrain')

    # 학습은 다른 스레드에서 돌아서 끝날 때까지 기다린다
    deadline = time.time() + 30
    while not get(server, '/api/ai/status')['model_ready']:
        assert time.time() < deadline, '30초 안에 학습이 끝나지 않았다'
        time.sleep(0.05)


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


def test_dashboard_opens_with_and_without_data(server):
    client = server.app.test_client()
    assert '경고 없음' in client.get('/dashboard').get_data(as_text=True)

    train(server)
    send(server, GAS)
    assert 'ANOMALY_GAS' in client.get('/dashboard').get_data(as_text=True)
