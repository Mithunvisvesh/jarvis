import { useJarvis } from '../context/useJarvis';
import { useReminderForm } from '../context/useReminderForm';
import { Calendar, Plus, Clock, CheckCircle2, Circle, Trash2 } from 'lucide-react';

export default function Agenda() {
  const { reminders, toggleReminder, removeReminder } = useJarvis();
  const form = useReminderForm();

  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      flex: 1,
      overflow: 'hidden',
      gap: '12px',
      marginTop: '8px'
    }}>
      {/* Header */}
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center'
      }}>
        <div style={{
          fontFamily: 'var(--font-nav)',
          fontSize: '12px',
          fontWeight: 'bold',
          letterSpacing: '1.5px',
          color: 'var(--accent-cyan)',
          display: 'flex',
          alignItems: 'center',
          gap: '6px'
        }}>
          <Calendar size={14} />
          AGENDA
        </div>
        
        <button 
          onClick={form.toggle}
          aria-label="Add a reminder"
          aria-expanded={form.isOpen}
          style={{
            background: 'none',
            color: 'var(--accent-cyan)',
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '2px',
            borderRadius: '4px',
            transition: 'all 0.2s',
            border: '1px solid rgba(0, 212, 255, 0.25)',
          }}
          onMouseEnter={(e) => {
            e.currentTarget.style.backgroundColor = 'rgba(0, 212, 255, 0.1)';
            e.currentTarget.style.boxShadow = 'var(--glow-cyan)';
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.backgroundColor = 'transparent';
            e.currentTarget.style.boxShadow = 'none';
          }}
        >
          <Plus size={12} />
        </button>
      </div>

      {/* Add Reminder Form */}
      {form.isOpen && (
        <form onSubmit={form.submit} className="cyber-panel" style={{
          padding: '10px',
          borderRadius: '4px',
          display: 'flex',
          flexDirection: 'column',
          gap: '8px',
          borderLeft: '3px solid var(--accent-cyan)',
        }}>
          <input 
            type="text"
            placeholder="Reminder task..."
            value={form.text}
            aria-label="What to remind you about"
            onChange={(e) => form.setText(e.target.value)}
            required
            style={{
              background: 'rgba(0, 0, 0, 0.5)',
              border: '1px solid rgba(0, 212, 255, 0.2)',
              borderRadius: '2px',
              padding: '4px 8px',
              color: 'var(--text-primary)',
              fontSize: '11px',
              fontFamily: 'var(--font-body)',
              outline: 'none'
            }}
          />
          <div style={{ display: 'flex', gap: '6px' }}>
            <input 
              type="text"
              placeholder="e.g. 10:00 AM"
              value={form.time}
              aria-label="When"
              onChange={(e) => form.setTime(e.target.value)}
              style={{
                background: 'rgba(0, 0, 0, 0.5)',
                border: '1px solid rgba(0, 212, 255, 0.2)',
                borderRadius: '2px',
                padding: '4px 8px',
                color: 'var(--text-primary)',
                fontSize: '11px',
                fontFamily: 'var(--font-mono)',
                outline: 'none',
                flex: 1
              }}
            />
            <button type="submit" style={{
              background: 'var(--accent-cyan)',
              color: '#000',
              border: 'none',
              padding: '0 12px',
              borderRadius: '2px',
              cursor: 'pointer',
              fontSize: '10px',
              fontFamily: 'var(--font-nav)',
              fontWeight: 'bold'
            }}>
              QUEUE
            </button>
          </div>
          <p role="alert" style={{ margin: 0, fontSize: '12px', color: 'var(--accent-orange)' }}>{form.problem}</p>
        </form>
      )}

      {/* Reminders List */}
      <div style={{
        display: 'flex',
        flexDirection: 'column',
        gap: '8px',
        overflowY: 'auto',
        flex: 1,
        paddingRight: '2px'
      }}>
        {reminders.length === 0 ? (
          <div style={{
            fontSize: '11px',
            color: 'var(--text-dark)',
            textAlign: 'center',
            padding: '20px 0',
            fontStyle: 'italic',
            fontFamily: 'var(--font-mono)'
          }}>
            AGENDA_EMPTY
          </div>
        ) : (
          reminders.map((rem) => (
            <div 
              key={rem.id}
              className="cyber-panel"
              style={{
                padding: '10px',
                borderRadius: '4px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                flexWrap: 'wrap',
                gap: '6px',
                opacity: rem.completed ? 0.6 : 1,
                borderLeft: rem.completed 
                  ? '3px solid var(--text-dark)' 
                  : '3px solid var(--accent-cyan)',
                transition: 'all 0.2s ease'
              }}
            >
              <button
                onClick={() => toggleReminder(rem.id)}
                aria-pressed={rem.completed}
                title={rem.completed ? 'Open again' : 'Mark as done'}
                className="plain-button"
                style={{ display: 'flex', alignItems: 'center', gap: '8px', flex: '1 1 150px', overflow: 'hidden' }}
              >
                <span style={{ color: rem.completed ? 'var(--text-dark)' : 'var(--accent-cyan)', display: 'flex', alignItems: 'center' }}>
                  {rem.completed ? <CheckCircle2 size={13} /> : <Circle size={13} />}
                </span>
                <span style={{
                  fontSize: '11px',
                  textDecoration: rem.completed ? 'line-through' : 'none',
                  color: rem.completed ? 'var(--text-secondary)' : 'var(--text-primary)',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                  whiteSpace: 'nowrap'
                }}>
                  {rem.text}
                </span>
              </button>
              <div style={{
                display: 'flex',
                alignItems: 'center',
                gap: '8px'
              }}>
                <div style={{
                  fontSize: '10px',
                  fontFamily: 'var(--font-mono)',
                  color: rem.completed ? 'var(--text-dark)' : 'var(--accent-orange)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px'
                }}>
                  <Clock size={10} />
                  {rem.time}
                </div>
                <button
                  onClick={() => removeReminder(rem.id)}
                  aria-label={`Delete: ${rem.text}`}
                  style={{
                    background: 'none',
                    border: 'none',
                    color: rem.completed ? 'rgba(255, 255, 255, 0.2)' : 'var(--text-secondary)',
                    cursor: 'pointer',
                    padding: '2px',
                    display: 'flex',
                    alignItems: 'center',
                    transition: 'color 0.2s'
                  }}
                  onMouseEnter={(e) => e.currentTarget.style.color = 'var(--accent-pink)'}
                  onMouseLeave={(e) => e.currentTarget.style.color = rem.completed ? 'rgba(255, 255, 255, 0.2)' : 'var(--text-secondary)'}
                >
                  <Trash2 size={11} />
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
