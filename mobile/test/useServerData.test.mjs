// 서버가 일부 요청에 오류로 답할 때 앱이 무엇을 보여 줄지 확인한다. 실행: npm test
// 휴대폰 없이 훅만 실행하려고, react를 값만 기억하는 가짜로 바꾼다
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import test from 'node:test';

const slots = [];
let next = 0;
let poll;  // 훅이 3초마다 부르는 함수

const slot = (initial) => {
  const i = next++;
  slots[i] ??= { current: initial };
  return slots[i];
};

globalThis.fakeReact = {
  useRef: slot,
  useState: (initial) => {
    const s = slot(initial);
    return [s.current, (v) => { s.current = typeof v === 'function' ? v(s.current) : v; }];
  },
  useEffect: (effect) => { if (!poll) effect(); },  // 처음 그릴 때만 실행한다
};

globalThis.setInterval = (callback) => { poll = callback; };

registerHooks({
  resolve(specifier, context, nextResolve) {
    if (specifier === 'react') {
      const source = 'export const { useState, useEffect, useRef } = globalThis.fakeReact;';
      return { url: `data:text/javascript,${encodeURIComponent(source)}`, shortCircuit: true };
    }
    // 앱의 import에는 확장자가 없어서 붙여 준다
    return nextResolve(/^\.\.?\/.*\/\w+$/.test(specifier) ? `${specifier}.ts` : specifier, context);
  },
});

const { useServerData } = await import('../src/hooks/useServerData.ts');

const READING = { ts: '2026-06-15T14:00:00+09:00', mq2_ao: 100, flame_ao: 811, received_at: '2026-06-15 14:00:00', anomaly: 1 };
const ANSWERS = {
  '/api/latest':    READING,
  '/api/readings':  [READING],
  '/api/alerts':    [{ id: 1, ts: READING.ts, type: 'ANOMALY_GAS', mq2_ao: 100, flame_ao: 811 }],
  '/api/ai/status': { mq2_ao_threshold: 22, flame_ao_threshold: 801 },
  '/health':        { db_ok: true, last_received_at: READING.received_at, data_stopped: false },
};

// failed에 있는 주소는 서버 오류(500)로 답한다. 그때 본문은 JSON이 아니라 HTML이다
async function refresh(...failed) {
  globalThis.fetch = async (url) => {
    const path = new URL(url).pathname;
    return failed.includes(path)
      ? new Response('<h1>Internal Server Error</h1>', { status: 500 })
      : Response.json(ANSWERS[path]);
  };
  if (!poll) render();
  await poll();
  return render();
}

function render() {
  next = 0;
  return useServerData();
}

test('서버가 오류로 답해도 받아 둔 경고, 그래프, 임계값을 지우지 않는다', async () => {
  const before = await refresh();
  assert.equal(before.state.alerts.length, 1);

  const after = await refresh('/api/alerts', '/api/readings', '/api/ai/status');
  assert.deepEqual(after.state.alerts, before.state.alerts);
  assert.deepEqual(after.history, before.history);
  assert.deepEqual(after.state.threshold, { gasThreshold: 22, flameThreshold: 801 });
});

test('지금 값을 받지 못하면 대시보드가 정상이라고 하지 않는다', async () => {
  assert.equal((await refresh()).state.device.status, 'online');
  assert.equal((await refresh('/api/latest')).state.device.status, 'unknown');
  assert.equal((await refresh('/health')).state.device.status, 'unknown');
  assert.equal((await refresh(...Object.keys(ANSWERS))).state.device.status, 'unknown');
});

test('경고 이력을 새로 받지 못하면 알린다', async () => {
  assert.equal((await refresh()).state.alertsStale, false);
  assert.equal((await refresh('/api/alerts')).state.alertsStale, true);
});

test('서버가 10초 넘게 답하지 않으면 연결할 수 없다고 한다', async (t) => {
  await refresh();
  t.mock.timers.enable({ apis: ['Date'], now: Date.now() + 11_000 });
  globalThis.fetch = () => new Promise(() => {});  // 연결은 됐는데 답이 없다
  poll();

  const { state } = render();
  assert.deepEqual([state.network, state.device.status, state.alertsStale], ['disconnected', 'unknown', true]);
  assert.equal(state.alerts.length, 1);
  assert.equal((await refresh()).state.network, 'connected');  // 다시 답하면 돌아온다
});
