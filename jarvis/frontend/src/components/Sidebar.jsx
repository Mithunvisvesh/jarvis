import { 
  MessageSquare, 
  Calendar, 
  Brain, 
  Target,
  Settings
} from 'lucide-react';

export default function Sidebar({ currentView, setCurrentView }) {
  const menuItems = [
    { id: 'chat', icon: MessageSquare, label: 'CHAT' },
    { id: 'agenda', icon: Calendar, label: 'AGENDA' },
    { id: 'knowledge', icon: Brain, label: 'MEMORY' },
    { id: 'missions', icon: Target, label: 'MISSIONS' },
  ];

  return (
    <nav aria-label="Main" style={{
      width: 'var(--space-16)',
      height: '100%',
      backgroundColor: 'rgba(5, 8, 16, 0.95)',
      borderRight: '1px solid var(--border-muted)',
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      padding: 'var(--space-5) 0',
      zIndex: 10,
      position: 'relative'
    }}>
      {/* JARVIS Symbol */}
      <div style={{
        width: 'var(--space-9)',
        height: 'var(--space-9)',
        borderRadius: 'var(--radius-full)',
        border: '2px double var(--accent-cyan)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        marginBottom: 'var(--space-10)',
        cursor: 'pointer',
        boxShadow: 'var(--glow-cyan)',
        position: 'relative'
      }} onClick={() => setCurrentView('chat')}>
        <div style={{
          width: 'var(--space-4)',
          height: 'var(--space-4)',
          borderRadius: 'var(--radius-full)',
          backgroundColor: 'var(--accent-cyan)',
          boxShadow: '0 0 8px var(--accent-cyan)',
        }} />
      </div>

      {/* Navigation Items */}
      <div style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 'var(--space-4)',
        flex: 1
      }}>
        {menuItems.map((item) => {
          const Icon = item.icon;
          const isActive = currentView === item.id;
          
          return (
            <button 
              key={item.id}
              aria-current={isActive ? 'page' : undefined}
              onClick={() => setCurrentView(item.id)}
              title={item.label}
              style={{
                width: 'var(--space-13)',
                height: 'var(--space-13)',
                borderRadius: 'var(--radius-lg)',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 'var(--space-1)',
                cursor: 'pointer',
                transition: 'color 0.15s ease, background-color 0.15s ease',
                position: 'relative',
                color: isActive ? 'var(--accent-cyan)' : 'var(--text-secondary)',
                backgroundColor: isActive ? 'rgba(0, 212, 255, 0.08)' : 'transparent',
                border: isActive ? '1px solid rgba(0, 212, 255, 0.3)' : '1px solid transparent',
                boxShadow: isActive ? '0 0 10px rgba(0, 212, 255, 0.1)' : 'none'
              }}
              onMouseEnter={(e) => {
                if (!isActive) {
                  e.currentTarget.style.color = 'var(--accent-cyan)';
                  e.currentTarget.style.backgroundColor = 'rgba(0, 212, 255, 0.03)';
                }
              }}
              onMouseLeave={(e) => {
                if (!isActive) {
                  e.currentTarget.style.color = 'var(--text-secondary)';
                  e.currentTarget.style.backgroundColor = 'transparent';
                }
              }}
            >
              <Icon size={18} />
              <span style={{
                fontSize: '8px',
                fontFamily: 'var(--font-nav)',
                fontWeight: 'bold',
                letterSpacing: '0.5px',
                color: isActive ? 'var(--accent-cyan)' : 'var(--text-secondary)',
                textTransform: 'uppercase'
              }}>
                {item.label}
              </span>
              
              {isActive && (
                <div style={{
                  position: 'absolute',
                  left: '0',
                  top: '25%',
                  height: '50%',
                  width: '3px',
                  backgroundColor: 'var(--accent-cyan)',
                  borderRadius: '0 var(--radius-sm) var(--radius-sm) 0',
                  boxShadow: '0 0 6px var(--accent-cyan)'
                }} />
              )}
            </button>
          );
        })}
      </div>

      {/* System Settings & Diagnostics (replacing Dev Mode toggle) */}
      <button 
        onClick={() => setCurrentView('settings')}
        aria-current={currentView === 'settings' ? 'page' : undefined}
        title="SYSTEM SETTINGS & DIAGNOSTICS"
        style={{
          width: 'var(--space-13)',
          height: 'var(--space-13)',
          borderRadius: 'var(--radius-lg)',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 'var(--space-1)',
          cursor: 'pointer',
          transition: 'color 0.15s ease, background-color 0.15s ease',
          position: 'relative',
          color: currentView === 'settings' ? 'var(--accent-cyan)' : 'var(--text-secondary)',
          backgroundColor: currentView === 'settings' ? 'rgba(0, 212, 255, 0.08)' : 'transparent',
          border: currentView === 'settings' ? '1px solid rgba(0, 212, 255, 0.3)' : '1px solid transparent',
          boxShadow: currentView === 'settings' ? '0 0 10px rgba(0, 212, 255, 0.1)' : 'none'
        }}
        onMouseEnter={(e) => {
          if (currentView !== 'settings') {
            e.currentTarget.style.color = 'var(--accent-cyan)';
            e.currentTarget.style.backgroundColor = 'rgba(0, 212, 255, 0.03)';
          }
        }}
        onMouseLeave={(e) => {
          if (currentView !== 'settings') {
            e.currentTarget.style.color = 'var(--text-secondary)';
            e.currentTarget.style.backgroundColor = 'transparent';
          }
        }}
      >
        <Settings size={18} />
        <span style={{
          fontSize: '8px',
          fontFamily: 'var(--font-nav)',
          fontWeight: 'bold',
          letterSpacing: '0.5px',
          color: currentView === 'settings' ? 'var(--accent-cyan)' : 'var(--text-secondary)',
          textTransform: 'uppercase'
        }}>
          SYSTEM
        </span>
        {currentView === 'settings' && (
          <div style={{
            position: 'absolute',
            left: '0',
            top: '25%',
            height: '50%',
            width: '3px',
            backgroundColor: 'var(--accent-cyan)',
            borderRadius: '0 var(--radius-sm) var(--radius-sm) 0',
            boxShadow: '0 0 6px var(--accent-cyan)'
          }} />
        )}
      </button>
    </nav>
  );
}
