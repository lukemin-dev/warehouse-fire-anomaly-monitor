# Raspberry Pi

라즈베리파이 4에서 MQ-2 가스/연기 센서와 SEN040132 불꽃 센서의 DO/AO 값을 읽어 서버로 전송합니다.

## 연결

| 부품 | 연결 |
| --- | --- |
| MQ-2 DO | GPIO17 |
| SEN040132 DO | GPIO27 |
| MQ-2 AO | MCP3008 CH0 |
| SEN040132 AO | MCP3008 CH1 |
| MCP3008 SPI | GPIO8, GPIO9, GPIO10, GPIO11 |

## 실행

```bash
pip install -r requirements.txt
export FIRE_SERVER_URL=http://<SERVER_HOST>:5000/api/event
python sensor_test.py
```

`sensor_test.py`는 `config`와 `network` 폴더를 함께 씁니다. 라즈베리파이로 옮길 때는 `raspberrypi` 폴더를 통째로 복사합니다.

SPI가 보이지 않으면 `sudo raspi-config`에서 SPI를 활성화하고 재부팅합니다.

## 서버에 보내지 못했을 때

서버가 꺼져 있거나 오류로 답하면 그 값을 `unsent.db`에 저장해 둡니다. 서버가 다시 답하면 오래된 값부터 보내고, 지금 값은 맨 마지막에 보냅니다. 서버가 마지막에 받은 값을 최신으로 보기 때문입니다.

- 최근 300개, 약 10분치를 남깁니다. 더 오래 끊기면 오래된 값부터 버립니다.
- 한 번에 30개씩 보냅니다. 한꺼번에 보내면 그동안 센서를 읽지 못합니다.
- 서버가 저장은 했는데 응답이 3초 안에 오지 않으면, 같은 값이 서버에 두 번 저장될 수 있습니다.

개수는 `config/settings.py`의 `MAX_PENDING`과 `RESEND_LIMIT`에서 바꿉니다.
