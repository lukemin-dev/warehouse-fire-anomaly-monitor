# config/settings.py
# 서버에 보내지 못한 값을 저장하는 설정. 핀 번호와 서버 주소는 sensor_test.py에 있다

import os

# 어디서 실행해도 같은 파일을 쓰도록 raspberrypi 폴더를 기준으로 정한다
LOCAL_DB_PATH   = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "unsent.db")
MAX_PENDING     = 300   # 보내지 못한 값을 남겨 두는 개수. 2초마다 하나이므로 최근 10분치
RESEND_LIMIT    = 30    # 밀린 값을 한 번에 보내는 개수. 너무 많으면 그동안 센서를 읽지 못한다
