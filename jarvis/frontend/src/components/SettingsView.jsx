import { useState, useEffect } from 'react';
import { useJarvis } from '../context/useJarvis';
import { 
  Settings as SettingsIcon, 
  User, 
  Terminal, 
  Database, 
  Trash2, 
  RefreshCw, 
  Cpu, 
  AlertCircle,
  ToggleLeft,
  ToggleRight,
  Volume2,
  Bell,
  FileText
} from 'lucide-react';
import ConfirmButton from './ConfirmButton';
import { getAiStatus, getNotesStatus } from '../services/api';
import { alertState, setAlertsWanted } from '../services/alerts';

function IdentityMatrixSection() {
  return (
    <div className="cyber-panel" style={{
      backgroundColor: 'rgba(10, 14, 24, 0.3)',
      borderLeft: '2px solid var(--accent-cyan)',
      padding: '16px',
      borderRadius: '4px',
      display: 'flex',
      flexDirection: 'column',
      gap: '12px'
    }}>
      <h2 style={{
        fontFamily: 'var(--font-header)',
        fontSize: '13px',
        fontWeight: 'bold',
        letterSpacing: '1px',
        color: 'var(--accent-cyan)',
        margin: 0,
        display: 'flex',
        alignItems: 'center',
        gap: '8px'
      }}>
        <User size={14} />
        JARVIS IDENTITY MATRIX
      </h2>
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
        gap: '12px',
        fontSize: '11px',
        fontFamily: 'var(--font-mono)',
        color: 'var(--text-secondary)'
      }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <span style={{ color: 'rgba(255, 255, 255, 0.4)', fontSize: '9px' }}>OPERATOR</span>
          <span style={{ color: 'var(--text-primary)', fontWeight: 'bold' }}>Mithun</span>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <span style={{ color: 'rgba(255, 255, 255, 0.4)', fontSize: '9px' }}>STATUS</span>
          <span style={{ color: 'var(--text-primary)' }}>4th-Semester B.Tech CSE Student</span>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <span style={{ color: 'rgba(255, 255, 255, 0.4)', fontSize: '9px' }}>CAPSTONE DEADLINE</span>
          <span style={{ color: 'var(--accent-pink)', fontWeight: 'bold' }}>July 6, 2026</span>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <span style={{ color: 'rgba(255, 255, 255, 0.4)', fontSize: '9px' }}>FOCUS OBJECTIVE</span>
          <span style={{ color: 'var(--text-primary)' }}>Google ADK 2.0 Capstone Project</span>
        </div>
      </div>
    </div>
  );
}

function AiModelSection() {
  const [status, setStatus] = useState(null);
  const [failed, setFailed] = useState(null);

  useEffect(() => {
    getAiStatus().then(setStatus).catch(err => setFailed(err.message));
  }, []);

  return (
    <div className="cyber-panel" style={{
      backgroundColor: 'rgba(10, 14, 24, 0.3)',
      borderLeft: '2px solid var(--accent-cyan)',
      padding: '16px',
      borderRadius: '4px',
      display: 'flex',
      flexDirection: 'column',
      gap: '10px',
      fontSize: '12px',
      lineHeight: 1.5,
      color: 'var(--text-secondary)'
    }}>
      <h2 style={{
        fontFamily: 'var(--font-header)',
        fontSize: '13px',
        fontWeight: 'bold',
        letterSpacing: '1px',
        color: 'var(--accent-cyan)',
        margin: 0,
        display: 'flex',
        alignItems: 'center',
        gap: '8px'
      }}>
        <Cpu size={14} />
        AI MODEL
      </h2>
      <p style={{ margin: 0, color: 'var(--text-primary)' }}>
        {failed || (status ? (status.active ? `Using ${status.active}.` : status.problem) : 'Checking...')}
      </p>
      {status && (
        <ul style={{ margin: 0, paddingLeft: '18px' }}>
          {status.models.map(model => <li key={model.label}>{model.label}: {model.state}</li>)}
        </ul>
      )}
      <p style={{ margin: 0 }}>
        Jarvis tries these free models in this order and never uses any other. For a question it answers with AI, it sends
        your message, your short profile, the last few chat messages and the memories, reminders or readings the answer needs. Greetings, stats,
        simple reminders and &quot;remember that...&quot; are handled on this computer.
      </p>
    </div>
  );
}

const ALERT_TEXTS = {
  on: 'Shows a desktop notification when a reminder is due and this page is in the background.',
  off: 'Off. Turn it on to get a desktop notification when a reminder is due and this page is in the background.',
  blocked: 'Your browser blocks notifications for this page. Allow them in the browser\'s site settings, then try again.',
  unsupported: 'This browser has no desktop notifications.'
};

function AlertsAndNotesSection() {
  const [alerts, setAlerts] = useState(alertState);
  const [notes, setNotes] = useState(null);

  useEffect(() => {
    getNotesStatus().then(setNotes).catch(() => {});
  }, []);

  return (
    <div className="cyber-panel" style={{
      backgroundColor: 'rgba(10, 14, 24, 0.3)',
      borderLeft: '2px solid var(--accent-cyan)',
      padding: '16px',
      borderRadius: '4px',
      display: 'flex',
      flexDirection: 'column',
      gap: '14px',
      fontSize: '12px',
      lineHeight: 1.5,
      color: 'var(--text-secondary)'
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px' }}>
        <div>
          <h2 style={sectionTitleStyle}><Bell size={14} /> DESKTOP ALERTS</h2>
          <p role="status" style={{ margin: '4px 0 0 0' }}>{ALERT_TEXTS[alerts]} It works while Jarvis is open in a tab.</p>
        </div>
        <button
          onClick={async () => setAlerts(await setAlertsWanted(alerts !== 'on'))}
          disabled={alerts === 'unsupported'}
          role="switch"
          aria-checked={alerts === 'on'}
          aria-label="Desktop alerts"
          className="plain-button"
          style={{ color: alerts === 'on' ? 'var(--accent-cyan)' : 'var(--text-secondary)', display: 'flex' }}
        >
          {alerts === 'on' ? <ToggleRight size={36} /> : <ToggleLeft size={36} />}
        </button>
      </div>
      <div style={{ borderTop: '1px solid rgba(255, 255, 255, 0.05)', paddingTop: '14px' }}>
        <h2 style={sectionTitleStyle}><FileText size={14} /> NOTES SEARCH</h2>
        <p style={{ margin: '4px 0 0 0' }}>
          {!notes || notes.folders.length === 0
            ? 'Off. To let Jarvis search your .md and .txt notes, put the full path of the folder in JARVIS_NOTES_DIRS in jarvis/.env and restart the server.'
            : `On, read-only, in: ${notes.folders.join('; ')}. ${notes.to_cloud
              ? 'Matching passages may be sent to the AI model (JARVIS_NOTES_TO_CLOUD is true).'
              : 'Passages stay on this computer and are never sent to the AI model.'}`}
        </p>
      </div>
    </div>
  );
}

const sectionTitleStyle = {
  fontFamily: 'var(--font-header)',
  fontSize: '13px',
  fontWeight: 'bold',
  letterSpacing: '1px',
  color: 'var(--accent-cyan)',
  margin: 0,
  display: 'flex',
  alignItems: 'center',
  gap: '8px'
};

function DeveloperModeSection({ isDeveloperMode, setIsDeveloperMode, ttsEnabled, setTtsEnabledPersisted }) {
  return (
    <div className="cyber-panel" style={{
      backgroundColor: 'rgba(10, 14, 24, 0.3)',
      borderLeft: '2px solid var(--accent-cyan)',
      padding: '16px',
      borderRadius: '4px',
      display: 'flex',
      flexDirection: 'column',
      gap: '14px'
    }}>
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center'
      }}>
        <div>
          <h2 style={{
            fontFamily: 'var(--font-header)',
            fontSize: '13px',
            fontWeight: 'bold',
            letterSpacing: '1px',
            color: 'var(--accent-cyan)',
            margin: 0,
            display: 'flex',
            alignItems: 'center',
            gap: '8px'
          }}>
            <Terminal size={14} />
            DEVELOPER MODE & AGENT DIAGNOSTICS
          </h2>
          <p style={{
            margin: '4px 0 0 0',
            fontSize: '10px',
            color: 'var(--text-secondary)'
          }}>
            Shows system readings, step times and the events of each request.
          </p>
        </div>
        <button 
          onClick={() => setIsDeveloperMode(!isDeveloperMode)}
          role="switch"
          aria-checked={isDeveloperMode}
          aria-label="Developer mode"
          style={{
            background: 'none',
            border: 'none',
            cursor: 'pointer',
            color: isDeveloperMode ? 'var(--accent-cyan)' : 'var(--text-secondary)',
            transition: 'color 0.2s',
            display: 'flex',
            alignItems: 'center'
          }}
        >
          {isDeveloperMode ? <ToggleRight size={36} /> : <ToggleLeft size={36} />}
        </button>
      </div>

      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        borderTop: '1px solid rgba(255, 255, 255, 0.05)',
        paddingTop: '14px'
      }}>
        <div>
          <h2 style={{
            fontFamily: 'var(--font-header)',
            fontSize: '13px',
            fontWeight: 'bold',
            letterSpacing: '1px',
            color: 'var(--accent-cyan)',
            margin: 0,
            display: 'flex',
            alignItems: 'center',
            gap: '8px'
          }}>
            <Volume2 size={14} />
            Voice Output (TTS)
          </h2>
          <p style={{
            margin: '4px 0 0 0',
            fontSize: '10px',
            color: 'var(--text-secondary)'
          }}>
            JARVIS reads its answers aloud. A stop button shows up while it speaks. Chrome recommended.
          </p>
        </div>
        <button 
          onClick={() => setTtsEnabledPersisted(!ttsEnabled)}
          role="switch"
          aria-checked={ttsEnabled}
          aria-label="Voice output"
          style={{
            background: 'none',
            border: 'none',
            cursor: 'pointer',
            color: ttsEnabled ? 'var(--accent-cyan)' : 'var(--text-secondary)',
            transition: 'color 0.2s',
            display: 'flex',
            alignItems: 'center'
          }}
        >
          {ttsEnabled ? <ToggleRight size={36} /> : <ToggleLeft size={36} />}
        </button>
      </div>

    </div>
  );
}

const cardStyle = {
  border: '1px solid rgba(255, 255, 255, 0.1)',
  borderRadius: '4px',
  padding: '12px',
  display: 'flex',
  flexDirection: 'column',
  justifyContent: 'space-between',
  gap: '12px',
  backgroundColor: 'rgba(10, 14, 24, 0.2)'
};

function SessionManagementSection() {
  const { startNewSession, wipeMemories, wipeDatabase, loadDemoData } = useJarvis();
  const [result, setResult] = useState(null);

  // The actions return the reason when they fail
  const run = async (action, message) => {
    const problem = await action();
    setResult(problem ? { text: problem, failed: true } : { text: message });
  };

  return (
    <div className="cyber-panel" style={{
      backgroundColor: 'rgba(10, 14, 24, 0.3)',
      borderLeft: '2px solid var(--accent-pink)',
      padding: '16px',
      borderRadius: '4px',
      display: 'flex',
      flexDirection: 'column',
      gap: '14px'
    }}>
      <h2 style={{
        fontFamily: 'var(--font-header)',
        fontSize: '13px',
        fontWeight: 'bold',
        letterSpacing: '1px',
        color: 'var(--accent-pink)',
        margin: 0,
        display: 'flex',
        alignItems: 'center',
        gap: '8px'
      }}>
        <Database size={14} />
        CHAT AND SAVED DATA
      </h2>
      
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
        gap: '16px'
      }}>
        <div style={cardStyle}>
          <div>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--text-primary)', fontWeight: 'bold' }}>CLEAR CHAT LOG</span>
            <p style={{ margin: '4px 0 0 0', fontSize: '11px', color: 'var(--text-secondary)' }}>Starts a new chat in this browser. Memories, missions and reminders are kept.</p>
          </div>
          <ConfirmButton icon={<Trash2 size={12} />} label="CLEAR CHAT" confirmLabel="CONFIRM CLEAR?" onConfirm={() => run(startNewSession, 'New chat started.')} />
        </div>

        <div style={cardStyle}>
          <div>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--text-primary)', fontWeight: 'bold' }}>WIPE MEMORY DATABASE</span>
            <p style={{ margin: '4px 0 0 0', fontSize: '11px', color: 'var(--text-secondary)' }}>Deletes all saved memories. Missions and reminders are kept. A backup copy stays in data/backups.</p>
          </div>
          <ConfirmButton icon={<RefreshCw size={12} />} label="WIPE MEMORIES" confirmLabel="CONFIRM WIPE?" onConfirm={() => run(wipeMemories, 'Memories deleted. A backup is in data/backups.')} />
        </div>

        <div style={cardStyle}>
          <div>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--text-primary)', fontWeight: 'bold' }}>LOAD DEMO DATASET</span>
            <p style={{ margin: '4px 0 0 0', fontSize: '11px', color: 'var(--text-secondary)' }}>Replaces all your memories, missions and reminders with demo data: 6 facts, 1 mission and 3 reminders. A backup copy of yours stays in data/backups.</p>
          </div>
          <ConfirmButton icon={<Database size={12} />} label="LOAD DEMO DATA" confirmLabel="REPLACE MY DATA?" onConfirm={() => run(loadDemoData, 'Demo data loaded. A backup of your data is in data/backups.')} />
        </div>

        <div style={cardStyle}>
          <div>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--text-primary)', fontWeight: 'bold' }}>DELETE EVERYTHING</span>
            <p style={{ margin: '4px 0 0 0', fontSize: '11px', color: 'var(--text-secondary)' }}>Deletes the chat and all memories, missions, reminders and activity traces. A backup copy stays in data/backups, without the traces.</p>
          </div>
          <ConfirmButton icon={<AlertCircle size={12} />} label="DELETE EVERYTHING" confirmLabel="CONFIRM DELETE?" onConfirm={() => run(wipeDatabase, 'Everything was deleted. A backup is in data/backups.')} />
        </div>
      </div>

      <p role="status" style={{ margin: 0, fontSize: '12px', color: result?.failed ? 'var(--accent-orange)' : 'var(--accent-green)' }}>
        {result?.text}
      </p>
    </div>
  );
}

function SystemBuildInfoSection() {
  return (
    <div style={{
      borderTop: '1px solid var(--border-muted)',
      paddingTop: '16px',
      display: 'flex',
      justifyContent: 'space-between',
      alignItems: 'center',
      fontFamily: 'var(--font-mono)',
      fontSize: '9px',
      color: 'rgba(255, 255, 255, 0.3)'
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
        <Cpu size={12} />
        <span>JARVIS CORE ENGINE v2.0.0</span>
      </div>
      <span>GOOGLE ADK 2.0 WORKFLOW RUNTIME</span>
    </div>
  );
}

export default function SettingsView() {
  const { 
    isDeveloperMode, 
    setIsDeveloperMode, 
    ttsEnabled,
    setTtsEnabledPersisted
  } = useJarvis();

  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      height: '100%',
      backgroundColor: 'rgba(5, 8, 16, 0.65)',
      overflow: 'hidden',
      position: 'relative',
      transition: 'all 0.3s ease-in-out',
      width: '100%'
    }}>
      {/* Header Banner */}
      <div style={{
        padding: '16px 24px',
        borderBottom: '1px solid var(--border-muted)',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        background: 'rgba(10, 14, 24, 0.4)',
        flexShrink: 0
      }}>
        <div>
          <h1 style={{
            fontFamily: 'var(--font-header)',
            fontSize: '18px',
            fontWeight: '600',
            letterSpacing: '1.5px',
            color: 'var(--text-primary)',
            margin: 0,
            display: 'flex',
            alignItems: 'center',
            gap: '8px'
          }}>
            <SettingsIcon size={18} style={{ color: 'var(--accent-cyan)' }} />
            SYSTEM CORE SETTINGS
          </h1>
          <p style={{
            margin: '4px 0 0 0',
            fontSize: '11px',
            color: 'var(--text-secondary)',
            fontFamily: 'var(--font-mono)'
          }}>
            Operational configurations & identities
          </p>
        </div>
      </div>

      {/* Main Content Area */}
      <div style={{
        flex: 1,
        overflowY: 'auto',
        padding: '24px',
        display: 'flex',
        flexDirection: 'column',
        gap: '24px'
      }}>
        <IdentityMatrixSection />

        <AiModelSection />

        <AlertsAndNotesSection />

        <DeveloperModeSection 
          isDeveloperMode={isDeveloperMode} 
          setIsDeveloperMode={setIsDeveloperMode} 
          ttsEnabled={ttsEnabled}
          setTtsEnabledPersisted={setTtsEnabledPersisted}
        />

        <SessionManagementSection />

        <SystemBuildInfoSection />
      </div>
    </div>
  );
}
