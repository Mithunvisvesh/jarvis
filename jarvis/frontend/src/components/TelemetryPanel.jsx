import { useJarvis } from '../context/useJarvis';
import { Server } from 'lucide-react';

export default function TelemetryPanel() {
  const { telemetry } = useJarvis();

  const loads = [
    { label: 'CPU LOAD', value: telemetry.cpuLoad },
    { label: 'RAM IN USE', value: telemetry.ramLoad },
    { label: 'DISK IN USE', value: telemetry.diskLoad },
    { label: 'GPU LOAD', value: telemetry.gpuLoad }
  ];

  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      gap: '16px',
      paddingBottom: '16px',
      borderBottom: '1px solid var(--border-muted)',
    }}>
      {/* Title */}
      <div style={{
        fontFamily: 'var(--font-nav)',
        fontSize: '12px',
        fontWeight: 'bold',
        letterSpacing: '1.5px',
        color: 'var(--accent-cyan)',
        marginBottom: '4px',
        display: 'flex',
        alignItems: 'center',
        gap: '6px'
      }}>
        <Server size={14} />
        DIAGNOSTIC TELEMETRY
      </div>

      {loads.map(({ label, value }) => (
        <div key={label} className="cyber-panel" style={{
          padding: '10px 12px',
          borderRadius: '4px',
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
            <span style={{ fontSize: '11px', fontFamily: 'var(--font-nav)', color: 'var(--text-secondary)' }}>
              {label}
            </span>
            <span style={{
              fontSize: '12px',
              fontFamily: 'var(--font-mono)',
              color: value === null ? 'var(--text-secondary)' : 'var(--accent-cyan)',
              fontWeight: 'bold'
            }}>
              {value === null ? 'not available' : `${value}%`}
            </span>
          </div>
          <div style={{
            height: '6px',
            width: '100%',
            backgroundColor: 'rgba(255, 255, 255, 0.05)',
            borderRadius: '3px',
            overflow: 'hidden'
          }}>
            <div style={{
              height: '100%',
              width: `${value ?? 0}%`,
              backgroundColor: 'var(--accent-cyan)',
              borderRadius: '3px',
              transition: 'width 0.8s cubic-bezier(0.4, 0, 0.2, 1)'
            }} />
          </div>
        </div>
      ))}
    </div>
  );
}
