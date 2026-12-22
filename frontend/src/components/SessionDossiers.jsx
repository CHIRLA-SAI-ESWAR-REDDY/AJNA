import { validateEvidence } from '../services/evidence.js';
import React, { useEffect, useState, useRef } from 'react';
import { liveCapture } from '../services/liveCapture';
import useAuthStore, { staffFetch } from '../stores/authStore';
import EvaluatorNotesDrawer from './EvaluatorNotesDrawer';
import EvaluatorRubricModal from './EvaluatorRubricModal';

const base = 'http://localhost:8000/api/sessions';

async function readEvidence(id) {
  const response = await staffFetch(base + '/' + id + '/evidence');
  const { evidence } = await response.json();
  return validateEvidence(decodeURIComponent(id), evidence);
}

async function readReport(id) {
  const response = await staffFetch(base + '/' + id + '/report');
  const report = await response.json();
  if (report.session_id !== decodeURIComponent(id)) throw Error('Session mismatch');
  validateEvidence(report.session_id, report.evidence);
  return report;
}

export function downloadReview(name, data) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

export default function SessionDossiers() {
  const [capture, setCapture] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [prompt, setPrompt] = useState('');
  const [reference, setReference] = useState('');
  const [mode, setMode] = useState('interview');
  const [panel, setPanel] = useState(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');

  async function run(operation) {
    setBusy(true);
    setError('');
    try {
      await operation();
    } catch {
      setError('Request failed. Check sign-in and database availability, then refresh before retrying.');
    } finally {
      setBusy(false);
    }
  }

  async function refresh() {
    const response = await staffFetch(base);
    const records = await response.json();
    setSessions(records);
    setCapture(current => records.some(row => row.id === current && row.status === 'active') ? current : null);
    setPanel(null);
  }

  useEffect(() => { run(refresh); }, []);

  async function change(path, body) {
    await staffFetch(base + path, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    });
    await refresh();
  }

  return (
    <section className="ajna-glass scroll-y" style={{ margin: 16, padding: 20, overflowY: 'auto', color: '#e2e8f0' }}>
      <h2>Session dossiers</h2>
      <p>Create a record, start the session, then choose your devices. Close capture before stopping the session.</p>
      <div style={{ display: 'flex', gap: 12, marginBlock: 16 }}>
        <select aria-label="Session mode" style={{ background: '#172033' }} value={mode} onChange={e => setMode(e.target.value)}>
          {['interview', 'communication', 'proctoring'].map(value => <option key={value}>{value}</option>)}
        </select>
        <button className="btn-primary" disabled={busy} onClick={() => run(() => change('', { mode, prompt: prompt.trim(), reference_answer: mode === 'interview' ? reference.trim() : '' }))}>Create session</button>
        <button className="btn-glass" disabled={busy} onClick={() => run(refresh)}>Refresh</button>
      </div>
      <div style={{display:'grid', gap:10, maxWidth:780, marginBottom:20}}>
        <label>Session prompt (optional)
          <input style={inputStyle} maxLength={2000} value={prompt} onChange={e => setPrompt(e.target.value)} placeholder="Question or speaking task" />
        </label>
        {mode === 'interview' && <label>Reference answer (optional)
          <textarea style={inputStyle} rows={2} maxLength={4000} value={reference} onChange={e => setReference(e.target.value)} placeholder="Compare transcript segments with this answer using the local language model" />
        </label>}
      </div>
      {busy && <p role="status">Updating sessions...</p>}
      {error && <p role="alert">{error}</p>}
      {!busy && !error && !sessions.length && <p>No sessions yet.</p>}
      {capture && <CapturePanel key={capture} id={capture} close={() => setCapture(null)} />}
      {sessions.map(session => {
        const id = encodeURIComponent(session.id);
        const action = session.status === 'created' ? 'start' : session.status === 'active' ? 'stop' : null;
        return (
          <article key={id} style={{ borderTop: '1px solid #334155', paddingBlock: 16 }}>
            <strong>{session.config.mode} · {session.status}</strong>
            {session.config.prompt && <p>{session.config.prompt}</p>}
            <p>{session.id} · {new Date(session.created_at * 1000).toLocaleString()}</p>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: 8 }}>
              {action && <button className="btn-primary" disabled={busy || capture === session.id} onClick={() => run(() => change('/' + id + '/' + action))}>{action}</button>}
              {session.status === 'active' && !capture &&
                <button className="btn-glass" onClick={() => setCapture(session.id)}>Set up live capture</button>}
              <button className="btn-glass" onClick={() => setPanel({ id, type: 'notes' })}>Notes</button>
              <button className="btn-glass" onClick={() => setPanel({ id, type: 'rubric' })}>Rubric</button>
              <button className="btn-glass" disabled={busy} onClick={() => run(async () => {
                setPanel(null);
                const rows = await readEvidence(id);
                setPanel({ id, type: 'evidence', rows });
              })}>View evidence</button>
              <button className="btn-glass" disabled={busy} onClick={() => run(async () => {
                setPanel({ id, type: 'report', report: await readReport(id) });
              })}>View report</button>
              <button className="btn-glass" disabled={busy} onClick={() => run(async () => {
                downloadReview('review-' + id + '.json', await readReport(id));
              })}>Export report</button>
            </div>
            {panel?.type === 'report' && panel.id === id && <Report report={panel.report} close={() => setPanel(null)} />}
            {panel?.type === 'evidence' && panel.id === id && (
              <section aria-label="Saved evidence" style={{ marginTop: 16 }}>
                <button className="btn-glass" onClick={() => setPanel(null)}>Close evidence</button>
                <p>{panel.rows.length} saved observations. Review each flag before drawing conclusions.</p>
                {panel.rows.map(row => (
                  <details key={row.evidence_id} style={{ paddingBlock: 8 }}>
                    <summary>{row.modality} | {row.indicator} | {row.severity}</summary>
                    <p>{row.evidence_id} | {row.timestamp_start} to {row.timestamp_end} seconds</p>
                    <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{JSON.stringify(row.supporting_signals, null, 2)}</pre>
                  </details>
                ))}
              </section>
            )}
          </article>
        );
      })}
      {panel?.type === 'notes' && <EvaluatorNotesDrawer isOpen sessionId={panel.id} onClose={() => setPanel(null)} />}
      {panel?.type === 'rubric' && <EvaluatorRubricModal sessionId={panel.id} onClose={() => setPanel(null)} />}
    </section>
  );
}

function CapturePanel({ id, close }) {
  const video = useRef(null);
  const release = useRef(null);
  const [status, setStatus] = useState('');
  const [metrics, setMetrics] = useState({});
  const [text, setText] = useState('');
  useEffect(() => () => release.current?.(), []);
  function begin(useCamera) {
    if (release.current) return;
    setStatus('Requesting devices');
    release.current = liveCapture(id, video.current, useAuthStore.getState().getWsTicket, msg => {
      if (msg.type === 'telemetry_update') {
        setMetrics(old => ({ ...old, [msg.modality]: msg.payload }));
      }
      if (msg.type === 'evidence_created') setStatus(msg.payload.indicator + ' • review flag saved');
      if (msg.type === 'transcription') setText(old => [old, msg.payload?.text].filter(Boolean).join(' '));
    }, setStatus, useCamera);
  }
  return (
    <section aria-label="Live capture" style={{ padding: 16, background: '#0d1929' }}>
      <strong>Local devices · {id}</strong>
      <p>Camera frames and microphone audio go to the local evaluation service. Ajna stores transcript text, frame counts, audio duration and review flags locally. Raw recordings are not saved. Obtain consent before starting.</p>
      <video ref={video} muted playsInline width="320" />
      <p role="status">{status}</p>
      <p>Latest face count {metrics.vision?.face_count ?? '–'} · Audio RMS {metrics.audio_speech?.rms_energy ?? '–'}</p>
      {text && <p>{text}</p>}
      {!status && <button className="btn-primary" onClick={() => begin(true)}>Start camera and microphone</button>}
      {!status && <button className="btn-glass" onClick={() => begin(false)}>Start microphone only</button>}
      <button className="btn-glass" onClick={() => { release.current?.(); close(); }}>Close capture</button>
    </section>
  );
}


const inputStyle = {display:'block',width:'100%',background:'#101a30',color:'#edf4ff',padding:10,border:'1px solid #44536c',borderRadius:8,marginTop:6};

function Report({report, close}) {
  const o = report.observations;
  const scores = report.rubric?.human_scores;
  return <section style={{padding:20,marginTop:16,background:'#101a30',borderRadius:12,lineHeight:1.75,overflowWrap:'anywhere'}}>
    <button className="btn-glass" style={{float:'right'}} onClick={close}>Close report</button>
    <h3>Session report · {report.mode}</h3>
    {o.capture_pending && <p role="alert">Capture is open or ended unexpectedly. Reopen the report after capture finishes.</p>}
    {o.transcription_unavailable && <p role="alert">Speech recognition was unavailable for part or all of this session.</p>}
    <p>{o.audio_seconds} seconds of audio · {o.frames} frames analyzed · {o.word_count} transcribed words</p>
    {report.mode === 'communication' && <p>Words per minute including pauses · {o.words_per_minute ?? 'Insufficient audio or text'}</p>}
    {report.mode === 'interview' && <>
      <p>Reference answer · {report.reference_answer || 'None provided'}</p>
      <p>Whole-answer similarity · {o.whole_answer_similarity ?? 'Unavailable'}</p>
      {o.whole_answer_similarity == null && <small>Requires a closed capture, transcript, reference and local model. Long inputs are skipped to avoid truncation.</small>}
      <p>Mean segment similarity · {o.mean_segment_similarity ?? 'Unavailable'}</p>
      <small>Cosine similarity ranges from −1 to 1. This is not a grade. It measures wording and meaning overlap. Verify factual correctness separately.</small>
    </>}
    {report.mode === 'proctoring' && <p>{o.frames ? o.no_face+' frames without a detected face · '+o.multiple+' frames with multiple detections' : 'No video observations'}. Check framing and lighting before interpreting any flag.</p>}
    <h4>Transcript · elapsed captured audio</h4>
    {o.transcript.length === 0 && <p>No transcript saved.</p>}
    {o.transcript.map((s,i) => <p key={i}><strong>{s.seconds}s</strong> · {s.text} {s.similarity != null && <small> (similarity {s.similarity})</small>}</p>)}
    <h4>Review flags · {report.evidence.length}</h4>
    {report.evidence.map(e => <p key={e.evidence_id}>{e.timestamp_start.toFixed(1)}–{e.timestamp_end.toFixed(1)}s · {e.indicator}</p>)}
    <h4>Evaluator review</h4>
    {scores ? Object.entries(scores).map(([k,v]) => <p key={k}>{k} · {v}</p>) : <p>No ratings submitted.</p>}
    {report.notes.map(n => <p key={n.id}>{n.text}</p>)}
  </section>;
}
