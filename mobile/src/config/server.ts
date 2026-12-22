declare const process: {
  env: {
    EXPO_PUBLIC_SERVER_URL?: string;
  };
};

// Expo는 정확히 process.env.EXPO_PUBLIC_이름 으로 적은 곳만 빌드할 때 .env의 값으로 바꿔 준다.
// process.env?. 로 쓰면 바뀌지 않아서, 설치한 앱이 localhost로 연결한다.
const configuredServer = process.env.EXPO_PUBLIC_SERVER_URL?.trim();

export const SERVER_URL =
  configuredServer && configuredServer.length > 0
    ? configuredServer.replace(/\/$/, '')
    : 'http://localhost:5000';

export const SERVER_HOST_LABEL = SERVER_URL.replace(/^https?:\/\//, '');
