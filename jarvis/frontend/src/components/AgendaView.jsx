import { useJarvis } from '../context/useJarvis';
import { useReminderForm } from '../context/useReminderForm';
import { Calendar, Plus, Clock, CheckCircle2, Circle, Trash2, X, Pencil } from 'lucide-react';

export default function AgendaView() {
  const { reminders, toggleReminder, removeReminder } = useJarvis();
  const form = useReminderForm();

  // The server works out the state, so the page and the alerts always agree
  const inOrder = [...reminders].sort((a, b) => (a.dueAt || '9').localeCompare(b.dueAt || '9'));
  const overdueGroup = inOrder.filter(rem => rem.state === 'overdue');
  const todayGroup = inOrder.filter(rem => rem.state === 'today');
  const upcomingGroup = inOrder.filter(rem => rem.state === 'upcoming');
  const doneGroup = inOrder.filter(rem => rem.state === 'done');

  const renderReminderCard = (rem) => (
    <div 
      key={rem.id}
      className="cyber-panel"
      style={{
        padding: '16px 20px',
        borderRadius: '6px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '8px',
        opacity: rem.completed ? 0.7 : 1,
        borderLeft: rem.completed 
          ? '3px solid var(--text-dark)' 
          : (rem.state === 'overdue' 
              ? '3px solid var(--accent-pink)' 
              : '3px solid var(--accent-cyan)'),
        backgroundColor: 'rgba(10, 14, 24, 0.4)',
        transition: 'all 0.2s ease',
        marginBottom: '8px'
      }}
    >
      <button
        onClick={() => toggleReminder(rem.id)}
        aria-pressed={rem.completed}
        title={rem.completed ? 'Open again' : 'Mark as done'}
        className="plain-button"
        style={{ display: 'flex', alignItems: 'center', gap: '14px', flex: '1 1 180px' }}
      >
        <span style={{ color: rem.completed ? 'var(--text-dark)' : (rem.state === 'overdue' ? 'var(--accent-pink)' : 'var(--accent-cyan)'), display: 'flex', alignItems: 'center' }}>
          {rem.completed ? <CheckCircle2 size={18} /> : <Circle size={18} />}
        </span>
        <span style={{
          fontSize: '13.5px',
          textDecoration: rem.completed ? 'line-through' : 'none',
          color: rem.completed ? 'var(--text-secondary)' : 'var(--text-primary)',
          fontWeight: rem.completed ? 'normal' : '500',
          overflowWrap: 'anywhere'
        }}>
          {rem.text}
        </span>
      </button>
      
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '16px'
      }}>
        <div style={{
          fontSize: '11px',
          fontFamily: 'var(--font-mono)',
          color: rem.completed ? 'var(--text-dark)' : (rem.state === 'overdue' ? 'var(--accent-pink)' : 'var(--accent-orange)'),
          display: 'flex',
          alignItems: 'center',
          gap: '6px'
        }}>
          <Clock size={12} />
          <span>{rem.time}</span>
        </div>
        
        <button
          onClick={() => form.edit(rem)}
          aria-label={`Edit: ${rem.text}`}
          title="Edit"
          className="plain-button"
          style={{ color: 'var(--text-secondary)', padding: '4px', display: 'flex' }}
        >
          <Pencil size={13} />
        </button>
        <button
          onClick={() => removeReminder(rem.id)}
          aria-label={`Delete: ${rem.text}`}
          title="Remove Task"
          style={{
            background: 'none',
            border: 'none',
            color: rem.completed ? 'rgba(255, 255, 255, 0.15)' : 'var(--text-secondary)',
            cursor: 'pointer',
            padding: '4px',
            display: 'flex',
            alignItems: 'center',
            transition: 'color 0.2s'
          }}
          onMouseEnter={(e) => e.currentTarget.style.color = 'var(--accent-pink)'}
          onMouseLeave={(e) => e.currentTarget.style.color = rem.completed ? 'rgba(255, 255, 255, 0.15)' : 'var(--text-secondary)'}
        >
          <Trash2 size={13} />
        </button>
      </div>
    </div>
  );

  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      height: '100%',
      backgroundColor: 'rgba(5, 8, 16, 0.65)',
      overflow: 'hidden',
      position: 'relative',
      transition: 'all 0.3s ease-in-out',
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
            <Calendar size={18} style={{ color: 'var(--accent-cyan)' }} />
            AGENDA
          </h1>
          <p style={{
            margin: '4px 0 0 0',
            fontSize: '11px',
            color: 'var(--text-secondary)',
            fontFamily: 'var(--font-mono)'
          }}>
            Reminders, sorted by when they are due
          </p>
        </div>

        <button 
          onClick={form.toggle}
          style={{
            background: form.isOpen ? 'rgba(255, 0, 128, 0.1)' : 'rgba(0, 212, 255, 0.08)',
            border: form.isOpen ? '1px solid var(--accent-pink)' : '1px solid rgba(0, 212, 255, 0.3)',
            color: form.isOpen ? 'var(--accent-pink)' : 'var(--accent-cyan)',
            padding: '6px 12px',
            borderRadius: '4px',
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            gap: '6px',
            fontSize: '11px',
            fontFamily: 'var(--font-nav)',
            fontWeight: 'bold',
            transition: 'all 0.2s',
            boxShadow: form.isOpen ? 'none' : 'var(--glow-cyan)'
          }}
        >
          {form.isOpen ? (
            <>
              <X size={12} />
              <span>CANCEL</span>
            </>
          ) : (
            <>
              <Plus size={12} />
              <span>NEW TASK</span>
            </>
          )}
        </button>
      </div>

      {/* Main Workspace Area */}
      <div style={{
        flex: 1,
        padding: '24px',
        overflowY: 'auto',
        display: 'flex',
        flexDirection: 'column',
        gap: '16px'
      }}>
        {/* Add Task Panel */}
        {form.isOpen && (
          <form onSubmit={form.submit} className="cyber-panel" style={{
            padding: '20px',
            borderRadius: '6px',
            display: 'flex',
            flexDirection: 'column',
            gap: '12px',
            borderLeft: '4px solid var(--accent-cyan)',
            background: 'rgba(10, 14, 24, 0.9)',
            boxShadow: '0 4px 20px rgba(0,0,0,0.5)'
          }}>
            <h3 style={{
              fontSize: '12px',
              fontFamily: 'var(--font-nav)',
              fontWeight: 'bold',
              letterSpacing: '1px',
              color: 'var(--accent-cyan)',
              margin: 0
            }}>
              {form.isEditing ? 'EDIT REMINDER' : 'NEW REMINDER'}
            </h3>
            
            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              <label htmlFor="reminder-text" style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-secondary)' }}>
                TASK DESCRIPTION
              </label>
              <input 
                type="text"
                placeholder="What should JARVIS remind you about? (e.g., schedule sprint meeting)"
                value={form.text}
                id="reminder-text"
                key={form.isEditing ? 'edit' : 'new'}
                autoFocus
                onChange={(e) => form.setText(e.target.value)}
                required
                style={{
                  background: 'rgba(0, 0, 0, 0.4)',
                  border: '1px solid var(--border-muted)',
                  borderRadius: '4px',
                  padding: '10px 12px',
                  color: 'var(--text-primary)',
                  fontSize: '13px',
                  fontFamily: 'var(--font-body)',
                  outline: 'none',
                  transition: 'border-color 0.2s'
                }}
                onFocus={(e) => e.currentTarget.style.borderColor = 'var(--accent-cyan)'}
                onBlur={(e) => e.currentTarget.style.borderColor = 'var(--border-muted)'}
              />
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '16px' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', flex: 1 }}>
                <label htmlFor="reminder-when" style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-secondary)' }}>
                  WHEN
                </label>
                <input 
                  type="text"
                  placeholder={form.isEditing ? 'Leave empty to keep the time' : 'e.g. 2:00 PM, tomorrow at 5 PM, every Sunday at 9 AM'}
                  value={form.time}
                  id="reminder-when"
                  onChange={(e) => form.setTime(e.target.value)}
                  style={{
                    background: 'rgba(0, 0, 0, 0.4)',
                    border: '1px solid var(--border-muted)',
                    borderRadius: '4px',
                    padding: '10px 12px',
                    color: 'var(--text-primary)',
                    fontSize: '13px',
                    fontFamily: 'var(--font-mono)',
                    outline: 'none',
                    transition: 'border-color 0.2s'
                  }}
                  onFocus={(e) => e.currentTarget.style.borderColor = 'var(--accent-cyan)'}
                  onBlur={(e) => e.currentTarget.style.borderColor = 'var(--border-muted)'}
                />
              </div>

              <button type="submit" style={{
                background: 'var(--accent-cyan)',
                color: '#050810',
                border: 'none',
                padding: '0 24px',
                borderRadius: '4px',
                cursor: 'pointer',
                fontSize: '12px',
                fontFamily: 'var(--font-nav)',
                fontWeight: 'bold',
                alignSelf: 'flex-end',
                height: '38px',
                boxShadow: 'var(--glow-cyan)'
              }}>
                {form.isEditing ? 'SAVE' : 'QUEUE TASK'}
              </button>
            </div>
            <p role="alert" style={{ margin: 0, fontSize: '12px', color: 'var(--accent-orange)' }}>{form.problem}</p>
          </form>
        )}

        {/* Reminders List */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {reminders.length === 0 ? (
            <div style={{
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '80px 24px',
              color: 'var(--text-secondary)',
              fontFamily: 'var(--font-mono)',
              textAlign: 'center',
              gap: '16px',
              border: '1px dashed var(--border-muted)',
              borderRadius: '8px',
              background: 'rgba(10, 14, 24, 0.25)',
              opacity: 0.85
            }}>
              <Calendar size={36} style={{ color: 'var(--accent-cyan)', filter: 'drop-shadow(0 0 8px rgba(0, 212, 255, 0.35))' }} />
              <div style={{ fontSize: '13px', fontWeight: 'bold', color: 'var(--text-primary)', letterSpacing: '1px' }}>
                NO TEMPORAL OPERATIONS DETECTED
              </div>
              <div style={{ fontSize: '11px', maxWidth: '380px', lineHeight: '1.6', color: 'var(--text-secondary)' }}>
                Your schedule queue is currently empty. Initialize a new task using the <strong style={{ color: 'var(--accent-cyan)' }}>NEW TASK</strong> button above, or request scheduling in natural language.
              </div>
              <div style={{
                fontSize: '10px',
                color: 'var(--text-dark)',
                borderTop: '1px solid var(--border-muted)',
                paddingTop: '12px',
                width: '100%',
                maxWidth: '300px'
              }}>
                Try: "Remind me to finish slide deck tomorrow at 9:00 AM"
              </div>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
              {overdueGroup.length > 0 && (
                <div>
                  <h3 style={{
                    fontSize: '11px',
                    fontFamily: 'var(--font-header)',
                    color: 'var(--accent-pink)',
                    fontWeight: 'bold',
                    letterSpacing: '1px',
                    margin: '0 0 10px 0',
                    textTransform: 'uppercase',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px'
                  }}>
                    <span style={{
                      width: '6px',
                      height: '6px',
                      borderRadius: '50%',
                      backgroundColor: 'var(--accent-pink)',
                      boxShadow: 'var(--glow-pink)'
                    }} />
                    OVERDUE ({overdueGroup.length})
                  </h3>
                  {overdueGroup.map(renderReminderCard)}
                </div>
              )}

              {todayGroup.length > 0 && (
                <div>
                  <h3 style={{
                    fontSize: '11px',
                    fontFamily: 'var(--font-header)',
                    color: 'var(--accent-cyan)',
                    fontWeight: 'bold',
                    letterSpacing: '1px',
                    margin: '8px 0 10px 0',
                    textTransform: 'uppercase',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px'
                  }}>
                    <span style={{
                      width: '6px',
                      height: '6px',
                      borderRadius: '50%',
                      backgroundColor: 'var(--accent-cyan)',
                      boxShadow: 'var(--glow-cyan)'
                    }} />
                    TODAY ({todayGroup.length})
                  </h3>
                  {todayGroup.map(renderReminderCard)}
                </div>
              )}

              {upcomingGroup.length > 0 && (
                <div>
                  <h3 style={{
                    fontSize: '11px',
                    fontFamily: 'var(--font-header)',
                    color: 'var(--text-secondary)',
                    fontWeight: 'bold',
                    letterSpacing: '1px',
                    margin: '8px 0 10px 0',
                    textTransform: 'uppercase',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px'
                  }}>
                    <span style={{
                      width: '6px',
                      height: '6px',
                      borderRadius: '50%',
                      backgroundColor: 'var(--text-secondary)'
                    }} />
                    UPCOMING ({upcomingGroup.length})
                  </h3>
                  {upcomingGroup.map(renderReminderCard)}
                </div>
              )}

              {doneGroup.length > 0 && (
                <div>
                  <h3 style={{
                    fontSize: '11px',
                    fontFamily: 'var(--font-header)',
                    color: 'var(--text-secondary)',
                    fontWeight: 'bold',
                    letterSpacing: '1px',
                    margin: '8px 0 10px 0',
                    textTransform: 'uppercase',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px'
                  }}>
                    <span style={{
                      width: '6px',
                      height: '6px',
                      borderRadius: '50%',
                      backgroundColor: 'var(--text-secondary)'
                    }} />
                    DONE ({doneGroup.length})
                  </h3>
                  {doneGroup.map(renderReminderCard)}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
