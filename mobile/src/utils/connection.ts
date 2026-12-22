import type { DeviceStatus, NetworkStatus } from '../types';

// 서버의 GET /health 응답
export interface Health {
  db_ok: boolean;
  last_received_at: string | null;
  data_stopped: boolean | null;  // 서버가 DB를 읽지 못하면 null
}

// /health가 없는 예전 서버에서는 health가 null이다. 그때는 끊겼는지 알 수 없어서 전처럼 온라인으로 본다.
export function deviceStatus(health: Partial<Health> | null): DeviceStatus {
  if (health?.data_stopped === undefined) return 'online';
  if (health.data_stopped === null) return 'unknown';
  return health.data_stopped ? 'offline' : 'online';
}

// 화면에 있는 센서 값이 지금 값이 아니면 그 이유를, 지금 값이면 null을 돌려준다.
export function staleReason(network: NetworkStatus, device: DeviceStatus): string | null {
  if (network === 'disconnected') return '서버에 연결할 수 없습니다';
  if (device === 'offline') return '센서 값이 끊겼습니다';
  if (device === 'unknown') return '센서 상태를 확인하지 못했습니다';
  return null;
}

// 서버의 received_at은 시간대 표시가 없는 한국 시각이다. 다른 시간대의 휴대폰에서도 맞게 읽도록 바꾼다.
export function kstToIso(receivedAt: string): string {
  return `${receivedAt.replace(' ', 'T')}+09:00`;
}

export function lastSeenText(lastSeen: string): string {
  if (!lastSeen) return '받은 값 없음';
  return new Date(lastSeen).toLocaleString('ko-KR', {
    month: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit',
  });
}
