# API 명세

Flask 서버가 제공하는 주요 API입니다. 라즈베리파이 센서 수집 프로그램과 모바일 앱은 이 API를 통해 데이터를 주고받습니다.

## Base URL

```text
http://<SERVER_HOST>:5000
```

## POST /api/event

라즈베리파이에서 센서 데이터를 서버로 전송합니다.

### Request

```json
{
  "ts": "2026-06-15T14:00:00+09:00",
  "mq2_raw": 1,
  "mq2_status": "정상",
  "flame_raw": 1,
  "flame_status": "정상",
  "mq2_ao": 204,
  "flame_ao": 811
}
```

`ts`, `mq2_ao`, `flame_ao`만 저장합니다. 값이 숫자가 아니면 비워 두고, 0~1023을 벗어나면 가까운 끝값으로 바꿉니다.

### Response

```json
{
  "status": "ok",
  "threshold_mq2": 300,
  "threshold_flame": 500
}
```

이상으로 판정하면 `status`가 `anomaly`입니다.

## GET /api/latest

가장 최근 센서 데이터를 조회합니다.

### Response

```json
{
  "id": 1,
  "ts": "2026-06-15T14:00:00+09:00",
  "mq2_ao": 204,
  "flame_ao": 811,
  "received_at": "2026-06-15 14:00:00",
  "anomaly": 0
}
```

## GET /api/readings

최근 센서 데이터 100건을 새것부터 조회합니다. 모바일 앱의 그래프 화면에서 사용합니다.

### Response

```json
[
  {
    "id": 1,
    "ts": "2026-06-15T14:00:00+09:00",
    "mq2_ao": 204,
    "flame_ao": 811,
    "received_at": "2026-06-15 14:00:00",
    "anomaly": 0
  }
]
```

## GET /api/alerts

최근 경고 이력 50건을 새것부터 조회합니다.

같은 종류의 경고는 10초에 한 번만 기록합니다. 이때 시간은 서버가 받은 시각이 아니라 라즈베리파이가 값을 잰 시각(`ts`)으로 셉니다.

### Response

```json
[
  {
    "id": 1,
    "ts": "2026-06-15T14:05:00+09:00",
    "type": "ANOMALY_GAS",
    "mq2_ao": 520,
    "flame_ao": 811,
    "ai_anomaly": 1,
    "resolved_at": null
  }
]
```

## GET /health

서버가 DB를 읽을 수 있는지, 센서 값이 계속 들어오는지 확인합니다. 라즈베리파이가 꺼져도 `/api/latest`는 마지막으로 받은 값을 계속 돌려주기 때문에, 그것만 봐서는 데이터가 끊긴 것을 알 수 없습니다.

### Response

```json
{
  "db_ok": true,
  "last_received_at": "2026-06-15 14:00:00",
  "data_stopped": false
}
```

| 항목 | 뜻 |
| --- | --- |
| `db_ok` | DB를 읽을 수 있으면 `true`입니다. |
| `last_received_at` | 서버가 마지막 값을 받은 한국 시각입니다. 받은 값이 없으면 `null`입니다. |
| `data_stopped` | 10초 넘게 새 값이 없으면 `true`입니다. 라즈베리파이는 2초마다 값을 보냅니다. |

DB를 읽지 못하면 상태 코드가 503이고 `db_ok`는 `false`, 나머지는 `null`입니다. 데이터만 끊겼을 때는 200입니다. 이때 서버는 정상이고, 확인할 곳은 라즈베리파이와 네트워크입니다.

## GET /api/ai/status

AI 모델 상태와 자동 계산된 임계값을 조회합니다.

### Response

```json
{
  "model_ready": true,
  "data_count": 100,
  "train_count": 90,
  "min_required": 10,
  "anomaly_count": 3,
  "anomaly_rate": 3.0,
  "contamination": 0.01,
  "mq2_ao_threshold": 300,
  "flame_ao_threshold": 500,
  "train_stats_auto": {
    "mq2_mean": 120.5,
    "mq2_std": 30.2,
    "mq2_threshold": 300,
    "flame_mean": 811.0,
    "flame_std": 5.0,
    "flame_threshold": 500,
    "min_margin": 10
  },
  "train_stats": {
    "mq2_avg": 121.3,
    "mq2_max": 240,
    "mq2_min": 95,
    "flame_avg": 811.0,
    "flame_max": 812,
    "flame_min": 810
  }
}
```

`train_stats_auto`는 마지막으로 학습한 값 10개로, `train_stats`는 저장된 값 가운데 가스 임계값보다 낮은 것 전부로 계산합니다.

## GET /api/ai/history

앱 설정 화면에서 보여 주는 표본과 분포를 조회합니다.

| 항목 | 뜻 |
| --- | --- |
| `normal_samples` | 가스 임계값보다 낮은 최근 값 20개 |
| `anomaly_samples` | 이상으로 판정한 최근 값 20개 |
| `hourly_dist` | 가스 임계값보다 낮은 값이 시간대마다 몇 개인지 |
| `mq2_ao_buckets` | 가스 값을 50씩 나눴을 때 구간마다 몇 개인지 |

## 관리자 토큰

서버에 `FIRE_ADMIN_TOKEN`을 정해 두면, 재학습과 초기화를 요청할 때 아래 헤더가 있어야 합니다. 없거나 틀리면 401로 답하고 아무것도 바꾸지 않습니다. 정하지 않으면 헤더 없이 누구나 요청할 수 있습니다.

```text
Authorization: Bearer <FIRE_ADMIN_TOKEN>
```

토큰은 `openssl rand -hex 32`로 만든 값처럼 짐작하기 어려운 것을 씁니다.

## POST /api/ai/retrain

현재 저장된 정상 데이터 기준으로 AI 모델을 다시 학습합니다.

서버를 켤 때와 값이 처음 10개 모였을 때는 저절로 학습합니다. 이 API는 평소 값이 달라져서 기준을 다시 잡을 때 씁니다.

`FIRE_ADMIN_TOKEN`을 정했다면 관리자 토큰이 필요합니다.

## POST /api/ai/reset

센서 데이터와 경고 이력을 초기화하고 AI 모델 상태를 초기화합니다.

`FIRE_ADMIN_TOKEN`을 정했다면 관리자 토큰이 필요합니다.

## GET /dashboard

브라우저에서 확인할 수 있는 웹 대시보드를 반환합니다.

## 경고 타입

| Type | Meaning |
| --- | --- |
| `ANOMALY` | 임계값은 넘지 않았지만 AI가 이상으로 판단 |
| `ANOMALY_GAS` | 가스·연기 값이 임계값 이상 |
| `ANOMALY_FLAME` | 불꽃 값이 임계값 이하 |

가스와 불꽃이 함께 임계값을 넘으면 경고 두 건을 따로 저장합니다.
