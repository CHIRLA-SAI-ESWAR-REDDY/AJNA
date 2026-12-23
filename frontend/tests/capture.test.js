import test from 'node:test';
import assert from 'node:assert/strict';
import { liveCapture } from '../src/services/liveCapture.js';
import { packPacket } from '../src/services/packet.js';
import { setTimeout as delay } from 'node:timers/promises';

test('packet header matches server offsets and network byte order', () => {
  const before = Date.now();
  for (const type of [1, 2]) {
    const frame = packPacket(type, Uint8Array.of(8, 16).buffer);
    const view = new DataView(frame);
    assert.equal(view.getUint8(0), type);
    assert.ok(Number(view.getBigUint64(1)) >= before);
    assert.equal(view.getUint32(9), 2);
    assert.deepEqual([...new Uint8Array(frame, 13)], [8, 16]);
  }
});

function devices() {
  const state = { sockets: [], stops: 0, audioClosed: 0 };
  state.track = { stop() { state.stops++; } };
  state.stream = { getTracks: () => [state.track] };
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: {
    mediaDevices: { getUserMedia: async () => state.stream }
  }});
  globalThis.AudioContext = class {
    sampleRate = 16000;
    audioWorklet = { addModule: async () => {} };
    async resume() {}
    async close() { state.audioClosed++; }
    createGain() { return { gain: {}, connect() {} }; }
    createMediaStreamSource() { return { connect() {} }; }
  };
  globalThis.AudioWorkletNode = class {
    constructor() { this.port = state.port = {}; }
    connect(node) { return node; }
    disconnect() {}
  };
  globalThis.document = { createElement: () => ({
    getContext: () => ({ drawImage() {} }),
    toBlob: callback => callback(new Blob(['frame']))
  }) };
  globalThis.WebSocket = class {
    readyState = 1;
    bufferedAmount = 0;
    sent = [];
    constructor(url) { this.url = url; state.sockets.push(this); }
    send(data) { this.sent.push(data); }
    close() { this.onclose({ code: 1000 }); }
    verify(id) { this.onmessage({ data: JSON.stringify({ type: 'auth_verified', session_id: id }) }); }
  };
  state.video = { play: async () => {}, readyState: 4, videoWidth: 640, videoHeight: 480 };
  return state;
}

test('handshake, throttling, fresh ticket on reconnect and cleanup', async t => {
  const d = devices();
  let tickets = 0;
  const stop = liveCapture('a', d.video, async () => String(++tickets), () => {}, () => {});
  t.after(stop);
  await delay(10);
  const first = d.sockets[0];
  const audio = () => d.port.onmessage({ data: new ArrayBuffer(3200) });
  audio();
  first.verify('wrong');
  audio();
  assert.equal(first.sent.length, 0);
  first.verify('a');
  audio();
  assert.equal(first.sent[0].byteLength, 3213);
  first.bufferedAmount = 600000;
  audio();
  assert.equal(first.sent.length, 1);
  first.bufferedAmount = 0;
  await delay(260);
  assert.ok(first.sent.some(frame => new DataView(frame).getUint8(0) === 1));
  first.close();
  await delay(1100);
  assert.equal(tickets, 2);
  assert.notEqual(d.sockets[1].url, first.url);
  audio();
  assert.equal(d.sockets[1].sent.length, 0);
  stop();
  stop();
  assert.equal(d.stops, 1);
  assert.equal(d.audioClosed, 1);
  assert.equal(d.video.srcObject, null);
});

test('denied device permission never opens a socket', async () => {
  const d = devices();
  navigator.mediaDevices.getUserMedia = async () => { throw Error('Denied'); };
  liveCapture('a', d.video, async () => 'unused', () => {}, () => {});
  await delay(10);
  assert.equal(d.sockets.length, 0);
  assert.equal(d.audioClosed, 1);
});

test('cancel while waiting for permission releases late tracks', async () => {
  const d = devices();
  let resolve;
  navigator.mediaDevices.getUserMedia = () => new Promise(done => { resolve = done; });
  const stop = liveCapture('a', d.video, async () => 'unused', () => {}, () => {});
  await delay(10);
  stop();
  resolve(d.stream);
  await delay(10);
  assert.equal(d.stops, 1);
  assert.equal(d.sockets.length, 0);
});

test('microphone only never requests or sends camera frames', async t => {
  const d = devices();
  let constraints;
  navigator.mediaDevices.getUserMedia = async opts => { constraints = opts; return d.stream; };
  const stop = liveCapture('a', d.video, async () => 'local', () => {}, () => {}, false);
  t.after(stop);
  await delay(15);
  assert.equal(constraints.video, false);
  const ws = d.sockets[0];
  ws.verify('a');
  d.port.onmessage({ data: new ArrayBuffer(3200) });
  await delay(250);
  assert.deepEqual(ws.sent.map(v => new DataView(v).getUint8(0)), [2]);
  stop();
  assert.equal(d.stops, 1);
});

test('assigned capture uses question route and waits for save confirmation',async t=>{
 const d=devices()
 const received=[]
 const stop=liveCapture('uid',d.video,async()=>'short',m=>received.push(m.type),()=>{},true,'/ws/interview/uid/0')
 t.after(stop)
 await delay(20)
 const socket=d.sockets[0]
 assert.ok(socket.url.includes('/ws/interview/uid/0?ticket=short'))
 assert.equal(stop.finish(),false)
 socket.verify('uid')
 assert.equal(stop.finish(),true)
 assert.equal(socket.sent.at(-1).byteLength,0)
 assert.equal(received.length,0)
 socket.onmessage({data:JSON.stringify({type:'saved'})})
 assert.deepEqual(received,['saved'])
 assert.equal(d.audioClosed,1)
})
