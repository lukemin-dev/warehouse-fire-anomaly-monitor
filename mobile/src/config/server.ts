declare const process: {
  env: {
    EXPO_PUBLIC_SERVER_URL?: string;
    EXPO_PUBLIC_ADMIN_TOKEN?: string;
  };
};

// Expo는 정확히 process.env.EXPO_PUBLIC_이름 으로 적은 곳만 빌드할 때 .env의 값으로 바꿔 준다.
// process.env?. 로 쓰면 바뀌지 않아서, 설치한 앱이 localhost로 연결한다.
const configuredServer = process.env.EXPO_PUBLIC_SERVER_URL?.trim();
const adminToken       = process.env.EXPO_PUBLIC_ADMIN_TOKEN?.trim();

export const SERVER_URL =
  configuredServer && configuredServer.length > 0
    ? configuredServer.replace(/\/$/, '')
    : 'http://localhost:5000';

// 재학습과 초기화를 요청할 때만 붙인다. 서버의 FIRE_ADMIN_TOKEN과 같은 값이어야 한다.
export const ADMIN_HEADERS: Record<string, string> =
  adminToken ? { Authorization: `Bearer ${adminToken}` } : {};

export const SERVER_HOST_LABEL = SERVER_URL.replace(/^https?:\/\//, '');
