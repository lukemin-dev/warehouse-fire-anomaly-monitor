# 창고 화재·이상 징후 감지 시스템

라즈베리파이에 단 가스 센서와 불꽃 센서의 값을 서버로 모으고, 평소와 다르면 앱에 경고를 띄우는 캡스톤 프로젝트입니다. 창고를 가정하고 만들었습니다.

팀으로 진행했고, 저는 팀장으로 센서 수집과 서버, 앱 개발을 맡았습니다.

![불꽃 센서(왼쪽)와 가스 센서(오른쪽)](assets/photos/sensors-1.jpg)

## 처음에 막혔던 것

센서에서 나오는 신호는 두 가지입니다. 감지했는지를 0과 1로 알려 주는 디지털 신호와, 값이 조금씩 변하는 아날로그 신호입니다. 처음에는 디지털 신호만 연결했습니다. 그러면 감지됐는지 아닌지만 알 수 있어서, 불이 나기 전의 변화는 볼 수 없었습니다.

라즈베리파이는 아날로그 신호를 바로 읽지 못합니다. 그래서 MCP3008을 달아 0부터 1023 사이의 값으로 읽었습니다.

실제 화재 데이터는 구하기 어려웠습니다. 대신 정상일 때 모은 값으로 IsolationForest를 학습시키고, 거기서 벗어나면 이상으로 봅니다. 모델과 별개로 가스 값이 평소보다 많이 높거나 불꽃 값이 많이 낮아도 경고합니다. 불꽃 센서는 불꽃이 가까울수록 값이 낮아집니다.

## 동작 순서

```mermaid
flowchart LR
  GAS["MQ-2 가스 센서"] --> ADC["MCP3008"]
  FLAME["SEN040132 불꽃 센서"] --> ADC
  ADC --> RPI["라즈베리파이 4"]
  RPI -->|2초마다| API["Flask 서버 (AWS EC2)"]
  API --> DB[("SQLite")]
  API --> AI["IsolationForest"]
  API --> APP["모바일 앱"]
  API --> WEB["웹 화면"]
```

1. 라즈베리파이가 2초마다 센서 값을 서버로 보냅니다. 서버가 답하지 않으면 최근 10분치까지 저장해 두고, 다시 답하면 순서대로 보냅니다.
2. 서버가 값을 저장하고 이상인지 판단합니다.
3. 앱은 3초마다 서버에서 상태, 그래프, 경고 이력을 가져옵니다. 10초 넘게 새 값이 없으면 센서 값이 끊겼다고 알리고, 마지막으로 받은 시각을 보여 줍니다.

서버는 처음 받은 값 10개로 평소 상태를 학습한 뒤부터 판단합니다. 서버를 껐다 켜면 저장된 값으로 바로 다시 학습합니다.

라이터 가스를 가까이 대는 시험을 100번 했을 때 90번 넘게 이상으로 잡아냈습니다. 놓친 건 센서와 거리가 멀 때였습니다.

## 앱 화면

| 첫 화면 | 실시간 그래프 | 경고 이력 |
|---|---|---|
| ![앱 첫 화면](assets/screenshots/mobile-dashboard.jpg) | ![실시간 그래프](assets/screenshots/mobile-graph.jpg) | ![경고 이력](assets/screenshots/mobile-alerts.jpg) |

서버를 연결하기 전, 개발 초기에 예시 값으로 띄운 화면입니다.

## 쓴 기술

| 부분 | 폴더 | 기술 |
|---|---|---|
| 센서 | [`raspberrypi/`](raspberrypi) | Raspberry Pi 4, MQ-2, SEN040132, MCP3008, Python |
| 서버 | [`server/`](server) | Flask, SQLite, scikit-learn, AWS EC2 |
| 앱 | [`mobile/`](mobile) | React Native(Expo), TypeScript |

## 실행

서버:

```bash
cd server
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export FIRE_DB_PATH=~/warehouse-server/sensor.db
python app.py
```

재학습과 데이터 초기화를 아무나 못 하게 하려면 서버를 켜기 전에 `FIRE_ADMIN_TOKEN`을 정하고, 앱의 `.env`에도 같은 값을 `EXPO_PUBLIC_ADMIN_TOKEN`으로 적습니다. 정하지 않으면 누구나 할 수 있습니다.

라즈베리파이:

```bash
cd raspberrypi
pip install -r requirements.txt
export FIRE_SERVER_URL=http://<SERVER_HOST>:5000/api/event
python sensor_test.py
```

값이 서버까지 들어오는지는 `http://<SERVER_HOST>:5000/health`에서 확인합니다. 10초 넘게 새 값이 없으면 `data_stopped`가 `true`로 나옵니다.

앱:

```bash
cd mobile
npm install
cp .env.example .env   # EXPO_PUBLIC_SERVER_URL에 서버 주소를 적습니다
npm start
```

핀 연결은 [raspberrypi/README.md](raspberrypi/README.md)에 있습니다.

> 따라 만들 때 주의할 점이 있습니다. MQ-2의 아날로그 출력은 3.3V를 넘을 수 있는데, 라즈베리파이와 MCP3008은 3.3V 기준입니다. 중간에 전압을 낮추는 회로를 넣어야 합니다. 이 프로젝트에는 아직 넣지 못했습니다.

## 테스트

센서가 없어도 확인할 수 있습니다. 서버에는 평소 값과 이상한 값을 흉내 내어 보내고, 저장과 경고가 맞는지 봅니다. 라즈베리파이 쪽은 서버가 꺼졌다 켜져도 값이 빠지지 않는지 봅니다.

```bash
pip install -r server/requirements-dev.txt -r raspberrypi/requirements-dev.txt
python -m pytest
```

PR을 올리거나 main에 합칠 때 GitHub Actions에서도 같은 테스트가 돌아갑니다. 앱은 센서 값이 끊겼을 때 무엇을 보여 줄지 정하는 부분만 테스트가 있습니다. 화면은 테스트하지 않습니다. 대신 타입이 맞는지, 앱 번들이 만들어지는지, `.env`의 값이 들어가는지 확인합니다.

```bash
cd mobile
npm run typecheck
npm test   # Node.js 22.18 이상
```

## 문서

- [시스템 구성도](docs/architecture.md), [API 명세](docs/api.md), [DB 구조](docs/erd.md)
- [시연 순서](docs/demo-scenario.md), [개발 일정](docs/development-schedule.md)
- 진행 기록: [5월 7일](docs/progress-2026-05-07.md), [5월 15일](docs/progress-2026-05-15.md)
- [앞으로 고칠 것](docs/improvement-roadmap.md)

## 아직 부족한 것

- 라이터 가스를 대 본 시험이라 실제 화재를 얼마나 잘 잡는지는 모릅니다.
- 센서 값은 거리, 바람, 전원, 온도와 습도에 따라 달라집니다.
- 서버가 HTTPS가 아니라서 관리자 토큰도 암호화되지 않은 채 오갑니다. 센서 값을 받는 API에는 인증이 없습니다.
- 푸시 알림이 없어서 앱을 열어야 경고를 볼 수 있습니다.
