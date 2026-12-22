// 센서 값이 끊겼을 때 앱이 무엇을 보여 줄지 확인한다. 실행: npm test
import assert from 'node:assert/strict';
import test from 'node:test';

import { deviceStatus, kstToIso, lastSeenText, staleReason } from '../src/utils/connection.ts';

const health = (data_stopped) => ({ db_ok: data_stopped !== null, last_received_at: null, data_stopped });

test('라즈베리파이 상태는 /health의 data_stopped를 따른다', () => {
  assert.equal(deviceStatus(health(false)), 'online');
  assert.equal(deviceStatus(health(true)), 'offline');
  assert.equal(deviceStatus(health(null)), 'unknown'); // 서버가 DB를 읽지 못함
});

test('/health가 없는 예전 서버에서는 전처럼 온라인으로 본다', () => {
  assert.equal(deviceStatus(null), 'online');
  assert.equal(deviceStatus({ error: 'not found' }), 'online');
});

test('화면의 값이 지금 값이 아니면 이유를 알려 준다', () => {
  assert.equal(staleReason('connected', 'online'), null);
  assert.equal(staleReason('connected', 'offline'), '센서 값이 끊겼습니다');
  assert.equal(staleReason('connected', 'unknown'), '센서 상태를 확인하지 못했습니다');
  assert.equal(staleReason('disconnected', 'offline'), '서버에 연결할 수 없습니다');
});

test('서버가 보낸 한국 시각을 휴대폰 시간대와 상관없이 읽는다', () => {
  assert.equal(new Date(kstToIso('2026-06-15 14:00:00')).toISOString(), '2026-06-15T05:00:00.000Z');
});

test('마지막으로 받은 시각이 없으면 없다고 한다', () => {
  assert.equal(lastSeenText(''), '받은 값 없음');
  assert.match(lastSeenText(kstToIso('2026-06-15 14:05:00')), /6월.*15일.*05/);
});
