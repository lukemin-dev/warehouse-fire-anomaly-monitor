# Server

Flask 기반 센서 데이터 수신 서버입니다. 라즈베리파이에서 `/api/event`로 전달한 데이터를 SQLite에 저장하고, IsolationForest 모델로 이상 징후를 판정합니다.

## 실행

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export FIRE_DB_PATH=~/warehouse-server/sensor.db
python app.py
```

## 주요 API

| Method | Path | Description |
| --- | --- | --- |
| POST | `/api/event` | 센서 데이터 수신 |
| GET | `/api/latest` | 최신 센서 데이터 |
| GET | `/api/readings` | 최근 센서 데이터 |
| GET | `/api/alerts` | 경고 이력 |
| GET | `/health` | DB와 센서 데이터 수신 상태 |
| GET | `/api/ai/status` | AI 모델 상태 |
| POST | `/api/ai/retrain` | 모델 재학습 (토큰 필요) |
| POST | `/api/ai/reset` | 데이터 및 모델 초기화 (토큰 필요) |
| GET | `/dashboard` | 웹 대시보드 |

토큰은 `FIRE_ADMIN_TOKEN` 환경 변수로 정합니다. 정하지 않으면 토큰 없이 누구나 재학습과 초기화를 할 수 있습니다.
