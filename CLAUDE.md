# 창고 화재·이상 징후 감지 시스템

라즈베리파이가 2초마다 가스·불꽃 센서 값을 보내면, Flask 서버가 SQLite에 저장하고 IsolationForest와 임계값으로 이상을 판단한다. 앱(Expo)은 3초마다 서버에서 값을 가져온다.

- `server/app.py`: 서버 전체 (API, 학습, 경고, 웹 화면)
- `raspberrypi/sensor_test.py`: 실제로 실행하는 수집 프로그램. 이름과 달리 테스트가 아니다. 못 보낸 값은 `network/local_store.py`가 저장한다
- `mobile/src/hooks/useServerData.ts`: 앱이 서버 값을 가져오는 곳

## 실행과 테스트

```bash
pip install -r server/requirements-dev.txt -r raspberrypi/requirements-dev.txt
python -m pytest                        # 저장소 루트에서. 서버와 라즈베리파이 테스트
cd mobile && npm test                   # Node.js 22.18 이상. npm ci 없이도 된다
cd mobile && npm ci && npm run typecheck
cd server && python app.py              # 5000번 포트. DB 위치는 FIRE_DB_PATH
```

## 지킬 것

- 화재 경보다. 지금 나는 경고가 하나라도 빠지게 바꾸지 않는다. 애매하면 경고하는 쪽을 고른다.
- 가스는 임계값 이상, 불꽃은 임계값 **이하**일 때 경고한다. 불꽃은 가까울수록 값이 낮다.
- 쿨다운은 받은 시각이 아니라 잰 시각(`ts`)으로, 종류별로 센다. DB 저장이 끝난 뒤에 기록한다.
- 판단은 `model`이 있는지로 한다. `MODEL_READY`는 학습이 끝났는지 알리는 값이라 재학습 중에는 False다.
- 서버를 켤 때의 학습은 이상으로 판정한 값을 빼고, 사람이 누른 재학습은 넣는다.
- 라즈베리파이는 밀린 값을 순서대로 다 보낸 뒤에 지금 값을 보낸다. 서버가 마지막에 받은 값을 최신으로 본다.
- 앱은 서버가 오류로 답했을 때 "경고 없음"이나 "정상"으로 보이면 안 된다.

## 함정

- `app.py`는 불러오는 순간 DB를 만들고 학습한다. 테스트는 `FIRE_DB_PATH`를 임시 폴더로 바꾼 뒤 불러온다.
- 모델, 임계값, 쿨다운은 전역 변수라 프로세스를 여러 개 띄우면 서로 달라진다.
- 가스 값이 처음부터 300 이상이면 학습이 되지 않고, 학습 전에는 경고도 없다.
- 처음 10개는 정상이라고 보고 학습한다. 그때 불꽃 값이 크게 흔들리면 불꽃 임계값이 0보다 낮아져 불꽃 경고가 나지 않을 수 있다.
- 앱을 켠 뒤 `/api/alerts`를 한 번도 받지 못했다면 경고 화면은 아직 "이력 없음"으로 보인다.
- `raspberrypi/`의 `network/sender.py`, `alerts/`, `sensors/`는 `sensor_test.py`가 쓰지 않는다. `sender.py`의 전송 형식은 서버와 맞지 않는다.
