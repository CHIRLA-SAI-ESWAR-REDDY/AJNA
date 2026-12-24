import {socketOrigin} from './origin.js'
import { packPacket } from './packet.js';

export function liveCapture(id, video, getTicket, receive, status, useCamera = true, endpoint = '/ws/') {
  if (endpoint === '/ws/') endpoint += encodeURIComponent(id);
  let ws, context, media, processor, frames, timeout, retry;
  let finishing = false, ready = false, ended = false, pending = false, attempts = 0;
  function stop(reason) {
    if (ended) return;
    ended = true;
    ready = false;
    clearInterval(frames);
    clearTimeout(timeout);
    clearTimeout(retry);
    if (processor) {
      processor.port.onmessage = null;
      processor.disconnect();
    }
    media?.getTracks().forEach(track => track.stop());
    video.srcObject = null;
    context?.close().catch(() => {});
    ws?.close();
    if (reason) status(reason);
  }
  function send(type, bytes) {
    if (ready && !ended && ws.readyState === 1 && ws.bufferedAmount < 512000)
      ws.send(packPacket(type, bytes));
  }
  async function connect() {
    try {
      if (ended) return;
      const ticket = await getTicket(id);
      if (ended) return;
      if (!ticket) return stop('Cannot authorize stream. Check login and session access.');
      const socket = new WebSocket(socketOrigin + endpoint +
        (endpoint.includes('?')?'&':'?') + new URLSearchParams({ ticket }));
      ws = socket;
      timeout = setTimeout(() => socket.close(), 60000);
      socket.onmessage = event => {
        if (ended || socket !== ws) return;
        let msg;
        try { msg = JSON.parse(event.data); } catch { return; }
        if (msg.type === 'auth_verified' && msg.session_id === id) {
          clearTimeout(timeout);
          ready = true;
          if (msg.until) receive(msg);
          status((useCamera ? 'Streaming camera and microphone' : 'Streaming microphone only') + (msg.transcription === false ? ' · Transcription unavailable' : ''));
        } else if (msg.type === 'saved') {stop(); receive(msg);} else if (ready) receive(msg);
      };
      socket.onclose = event => {
        if (ended || socket !== ws) return;
        clearTimeout(timeout);
        ready = false;
        if (finishing || event.code === 1008 || attempts >= 3) return stop('Stream stopped. Close and reopen to retry.');
        status('Reconnecting. No media is being sent.');
        retry = setTimeout(connect, 1000 * 2 ** attempts++);
      };
    } catch { stop('Cannot connect to the local service.'); }
  }
  async function start() {
    try {
      context = new AudioContext({ sampleRate: 16000 });
      await context.resume();
      if (ended) return;
      if (context.sampleRate !== 16000) throw new Error('Unsupported sample rate');
      await context.audioWorklet.addModule('/audio-processor.js');
      if (ended) return;
      const stream = await navigator.mediaDevices.getUserMedia({
        video: useCamera ? { width: 640, height: 480 } : false, audio: { channelCount: 1 }
      });
      if (ended) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      media = stream;
      media.getTracks().forEach(track => {
        track.onended = () => stop('A device disconnected.');
      });
      if (useCamera) {
        video.srcObject = media;
        await video.play();
        if (!video.videoWidth || !video.videoHeight) return stop('No camera frames. Close capture and try microphone only.');
      }
      if (ended) return;
      processor = new AudioWorkletNode(context, 'audio-stream-processor');
      processor.port.onmessage = event => send(2, event.data);
      context.createMediaStreamSource(media).connect(processor);
      const mute = context.createGain();
      mute.gain.value = 0;
      processor.connect(mute).connect(context.destination);
      if (useCamera) {
        const canvas = document.createElement('canvas');
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        const draw = canvas.getContext('2d');
        let lastFrame = 0
        frames = setInterval(() => {
          const interval=endpoint.startsWith('/ws/exam/')?400:200
          const now=performance.now()
          if(now-lastFrame<(ws?.bufferedAmount>128000?1000:interval)-10)return
          lastFrame=now
          if (!ready || pending || video.readyState < 2) return;
          pending = true;
          const source = ws;
          draw.drawImage(video, 0, 0);
          canvas.toBlob(async blob => {
            try {
              const data = await blob?.arrayBuffer();
              if (data && source === ws) send(1, data);
            } finally { pending = false; }
          }, 'image/jpeg', 0.75);
        }, 200);
      }
      status('Authenticating stream');
      await connect();
    } catch (error) {
      const reason = error.name === 'NotAllowedError' ? 'Permission denied. Check browser and Windows privacy settings.'
        : error.name === 'NotReadableError' ? 'Device busy or unavailable. Close other capture apps.'
        : 'Check your devices and browser permissions.';
      stop(reason + (useCamera ? ' Close capture to retry with microphone only.' : ''));
    }
  }
  start();
  stop.finish = () => {
    if (!ready || ws.readyState !== 1) return false;
    ready = false;
    media?.getTracks().forEach(track => track.stop());
    clearInterval(frames);
    finishing = true;
    ws.send(new ArrayBuffer(0));
    timeout = setTimeout(() => stop('Save confirmation timed out. Reopen to check your recording.'),30000);
    return true;
  };
  return stop;
}
