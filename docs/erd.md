# DB 구조

서버를 켜면 `server/app.py`의 `init_db()`가 SQLite에 테이블 두 개를 만듭니다. 센서 값과 경고를 따로 저장하고, 두 테이블을 잇는 외래 키는 없습니다.

```mermaid
erDiagram
    readings {
        INTEGER id PK
        TEXT ts "라즈베리파이가 잰 시각"
        INTEGER mq2_ao "가스·연기 값 0~1023"
        INTEGER flame_ao "불꽃 값 0~1023"
        TEXT received_at "서버가 받은 한국 시각"
        INTEGER anomaly "이상으로 판정하면 1"
    }
    alerts {
        INTEGER id PK
        TEXT ts "라즈베리파이가 잰 시각"
        TEXT type "경고 종류"
        INTEGER mq2_ao "경고할 때의 가스·연기 값"
        INTEGER flame_ao "경고할 때의 불꽃 값"
        INTEGER ai_anomaly "늘 1"
        TEXT resolved_at "아직 쓰지 않음"
    }
```

- 센서 값이 숫자가 아니면 그 칸을 비워 둡니다. 비어 있는 값은 판단과 학습에 쓰지 않습니다.
- 임계값과 모델은 DB에 저장하지 않습니다. 서버를 켤 때 저장된 값으로 다시 계산합니다.
- 라즈베리파이는 보내지 못한 값을 자기 쪽 `unsent.db`에 따로 저장합니다.
