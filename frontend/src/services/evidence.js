export function validateEvidence(sessionId, rows) {
  if (!Array.isArray(rows) || rows.some(row => !row?.evidence_id || row.session_id !== sessionId)) {
    throw new Error('Invalid evidence response');
  }
  return rows;
}
