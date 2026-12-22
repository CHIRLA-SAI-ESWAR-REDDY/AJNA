import React from 'react';
import WorkspaceHeader from './WorkspaceHeader';
import SessionDossiers from './SessionDossiers';

export default function EvaluatorCockpit({user, onLogout, onNavigateRole}) {
  return <div className="cockpit-shell" style={{WebkitAppRegion:'no-drag'}}>
    <WorkspaceHeader role="evaluator" activeTab="Session Dossiers" onLogout={onLogout} onNavigateRole={onNavigateRole} user={user} />
    <SessionDossiers />
  </div>;
}
