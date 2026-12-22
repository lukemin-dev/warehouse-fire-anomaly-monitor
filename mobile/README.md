# Mobile App

Expo/React Native 기반 모바일 모니터링 앱입니다. 서버 API를 3초마다 폴링해 대시보드, 실시간 그래프, 경고 이력, AI 모델 상태를 표시합니다.

## 실행

```bash
npm install
cp .env.example .env
npm start
```

`.env`의 `EXPO_PUBLIC_SERVER_URL`을 Flask 서버 주소로 설정합니다. 서버에 `FIRE_ADMIN_TOKEN`을 정했다면 `EXPO_PUBLIC_ADMIN_TOKEN`에 같은 값을 적습니다.

`.env`의 값은 빌드한 앱에 그대로 들어가서, APK를 뜯으면 볼 수 있습니다. 관리자 토큰을 넣어 빌드한 APK는 관리자에게만 줍니다.

## 화면

- 대시보드: 센서 상태와 시스템 상태
- 그래프: MQ-2/불꽃 AO 값 및 이상치 시각화
- 경고: 경고 이력
- 설정: AI 모델 상태, 재학습, 데이터 초기화
