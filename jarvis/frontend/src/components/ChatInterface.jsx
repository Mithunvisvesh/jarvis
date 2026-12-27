import { useState, useRef, useEffect } from 'react';
import { useJarvis } from '../context/useJarvis';
import { Send, ShieldAlert, Bell, Database, Mic, MicOff, VolumeX, Headphones } from 'lucide-react';
import DemoPanel from './DemoPanel';
import { useVoiceInput } from './useVoiceInput';
import { splitBold } from '../services/boldText';

function SystemStatus({ executionState, isConnected }) {
  let statusColor = 'var(--accent-green)';
  let glow = 'var(--glow-green)';
  let animation = 'none';

  if (!isConnected) {
    statusColor = 'var(--accent-pink)';
    glow = 'var(--glow-pink)';
  } else if (executionState === 'Analyzing Request' || executionState === 'Running System Tools') {
    statusColor = 'var(--accent-cyan)';
    glow = 'var(--glow-cyan)';
    animation = 'pulse-cyan 1.5s infinite ease-in-out';
  } else if (executionState === 'Routing Intent' || executionState === 'Synthesizing Response') {
    statusColor = 'var(--accent-pink)';
    glow = 'var(--glow-pink)';
    animation = 'pulse-pink 1.5s infinite ease-in-out';
  }

  return (
    <div 
      title={!isConnected ? "OFFLINE" : `SYSTEM STATUS: ${executionState.toUpperCase()}`}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '4px',
        marginLeft: '4px',
        cursor: 'help'
      }}
    >
      <span 
        style={{
          width: '8px',
          height: '8px',
          borderRadius: '50%',
          backgroundColor: statusColor,
          boxShadow: glow,
          display: 'inline-block',
          animation: animation,
          transition: 'all 0.3s ease'
        }} 
      />
    </div>
  );
}

const stagePercentages = {
  'Idle': 100,
  'Analyzing Request': 25,
  'Routing Intent': 50,
  'Running System Tools': 75,
  'Synthesizing Response': 90,
  'Completed': 100
};

const alertButtonStyle = (isMain) => ({
  background: isMain ? 'var(--accent-orange)' : 'none',
  border: isMain ? '1px solid var(--accent-orange)' : '1px solid rgba(255, 255, 255, 0.3)',
  color: isMain ? '#000' : 'var(--text-primary)',
  borderRadius: '2px',
  padding: '4px 8px',
  fontSize: '10px',
  fontFamily: 'var(--font-nav)',
  fontWeight: 'bold',
  cursor: 'pointer'
});

function ConfirmCard({ card, onAnswer }) {
  const isOpen = card.kind === 'open';
  return (
    <div style={{
      marginTop: '12px',
      padding: '10px 12px',
      border: '1px solid var(--accent-orange)',
      borderRadius: '4px',
      display: 'flex',
      flexWrap: 'wrap',
      gap: '10px',
      alignItems: 'center',
      justifyContent: 'space-between',
      fontSize: '13px'
    }}>
      <span style={{ overflowWrap: 'anywhere' }}>{card.outcome || (isOpen ? 'Open this?' : `Delete this ${card.kind}?`)} <strong>{card.title}</strong>{isOpen && <><br />{card.target}</>}</span>
      {!card.outcome && (
        <span style={{ display: 'flex', gap: '6px' }}>
          <button onClick={() => onAnswer(true)} aria-label={`${isOpen ? 'Open' : 'Delete'} ${card.title}`} style={alertButtonStyle(true)}>{isOpen ? 'OPEN' : 'DELETE'}</button>
          <button onClick={() => onAnswer(false)} aria-label={`${isOpen ? 'Don\'t open' : 'Keep'} ${card.title}`} style={alertButtonStyle(false)}>{isOpen ? 'CANCEL' : 'KEEP'}</button>
        </span>
      )}
    </div>
  );
}

const voiceButtonStyle = (isOn) => ({
  background: isOn ? 'rgba(255, 0, 128, 0.15)' : 'rgba(255, 255, 255, 0.05)',
  border: isOn ? '1px solid var(--accent-pink)' : '1px solid var(--border-muted)',
  color: isOn ? 'var(--text-primary)' : 'var(--text-secondary)',
  padding: '0 12px',
  borderRadius: '4px',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center'
});

function ActionCard({ actionTaken }) {
  const [isOpen, setIsOpen] = useState(false);
  
  return (
    <div style={{
      fontFamily: 'var(--font-mono)',
      fontSize: '11px',
      backgroundColor: 'rgba(0, 0, 0, 0.2)',
      borderLeft: '2px solid rgba(0, 212, 255, 0.4)',
      padding: '8px 12px',
      marginBottom: '12px',
      borderRadius: '0 4px 4px 0',
      color: 'rgba(255, 255, 255, 0.8)',
      letterSpacing: '0.5px'
    }}>
      <button 
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        style={{
          background: 'none',
          border: 'none',
          color: 'var(--accent-cyan)',
          fontFamily: 'var(--font-mono)',
          fontSize: '10px',
          fontWeight: 'bold',
          cursor: 'pointer',
          padding: 0,
          display: 'inline-flex',
          alignItems: 'center',
          gap: '4px',
          letterSpacing: '1px'
        }}
        aria-expanded={isOpen}
      >
        <span>{isOpen ? '▼' : '▶'}</span>
        <span>What I did</span>
      </button>
      {isOpen && (
        <div style={{ marginTop: '8px', borderTop: '1px solid rgba(0, 212, 255, 0.1)', paddingTop: '6px', whiteSpace: 'pre-wrap' }}>
          {actionTaken}
        </div>
      )}
    </div>
  );
}

export default function ChatInterface() {
  const { 
    messages, 
    isThinking, 
    executionState, 
    sendMessage, 
    isConnected,
    dueReminders,
    setReminderDone,
    snooze,
    dismiss,
    startNewSession,
    answerCard,
    speakText,
    isSpeaking,
    stopSpeaking
  } = useJarvis();
  const [input, setInput] = useState('');
  const messagesEndRef = useRef(null);
  
  const [resetStage, setResetStage] = useState(0); // 0 = idle, 1 = confirm
  const resetTimerRef = useRef(null);

  const { isSupported, isListening, isHandsFree, voiceError, start, stop, toggleHandsFree, listenAgain, discard } = useVoiceInput(sendMessage);

  const handleResetClick = () => {
    if (resetStage === 0) {
      setResetStage(1);
      resetTimerRef.current = setTimeout(() => {
        setResetStage(0);
      }, 3000); // 3 seconds timeout
    } else {
      if (resetTimerRef.current) {
        clearTimeout(resetTimerRef.current);
      }
      discard();
      startNewSession();
      setInput('');
      setResetStage(0);
    }
  };

  useEffect(() => {
    return () => {
      if (resetTimerRef.current) clearTimeout(resetTimerRef.current);
    };
  }, []);


  const toggleListening = () => {
    if (isListening) {
      stop();
    } else {
      stopSpeaking(); // so Jarvis doesn't hear itself
      setInput('');
      start();
    }
  };

  useEffect(() => stopSpeaking, [stopSpeaking]);

  const prevThinkingRef = useRef(false);
  useEffect(() => {
    if (prevThinkingRef.current === true && isThinking === false) {
      const lastMsg = messages[messages.length - 1];
      if (lastMsg?.model || lastMsg?.failed) speakText(lastMsg.text, listenAgain);
    }
    prevThinkingRef.current = isThinking;
  }, [isThinking, messages, speakText, listenAgain]);

  // Auto-scroll to bottom
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isThinking, executionState]);

  const handleSend = (e) => {
    e.preventDefault();
    if (isThinking || !input.trim()) return;
    stopSpeaking();
    sendMessage(input);
    setInput('');
  };

  const quickPrompts = [
    { text: 'Check my system stats' },
    { text: 'Schedule a reminder' },
    { text: 'Help me finish my capstone' }
  ];

  return (
    <div 
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        backgroundColor: 'rgba(5, 8, 16, 0.65)',
        overflow: 'hidden',
        position: 'relative',
        transition: 'all 0.3s ease-in-out'
      }}
    >
      {/* Header Banner */}
      <div className="chat-header" style={{
        padding: '16px 24px',
        borderBottom: '1px solid var(--border-muted)',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        background: 'rgba(10, 14, 24, 0.4)',
        flexShrink: 0
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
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
            JARVIS
            <span style={{
              fontSize: '9px',
              fontFamily: 'var(--font-mono)',
              color: 'var(--accent-cyan)',
              border: '1px solid var(--border-cyan)',
              padding: '1px 5px',
              borderRadius: '3px',
              background: 'rgba(0, 212, 255, 0.05)'
            }}>
              v2.0
            </span>
          </h1>
          <SystemStatus executionState={executionState} isConnected={isConnected} />
        </div>

        {/* Action Buttons */}
        <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
          {/* Due reminders count badge */}
          {dueReminders.length > 0 && (
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: '4px',
              color: 'var(--accent-orange)',
              border: '1px solid rgba(255, 107, 53, 0.4)',
              padding: '3px 8px',
              borderRadius: '10px',
              fontSize: '10px',
              fontFamily: 'var(--font-mono)',
              background: 'rgba(255, 107, 53, 0.08)',
              animation: 'pulse-pink 2s infinite'
            }}>
              <Bell size={10} style={{ fill: 'var(--accent-orange)' }} />
              <span>{dueReminders.length} ALERT</span>
            </div>
          )}

          <button 
            onClick={handleResetClick}
            title="Start a new chat (memories, missions and reminders are kept)"
            style={{
              background: resetStage === 1 ? 'rgba(255, 0, 0, 0.15)' : 'none',
              border: resetStage === 1 ? '1px solid #FF0000' : '1px solid rgba(255, 0, 128, 0.3)',
              color: resetStage === 1 ? '#FF0000' : 'var(--accent-pink)',
              padding: '4px 8px',
              borderRadius: '4px',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '6px',
              fontSize: '10px',
              fontFamily: 'var(--font-nav)',
              fontWeight: 'bold',
              transition: 'all 0.2s',
              boxShadow: resetStage === 1 ? '0 0 10px rgba(255, 0, 0, 0.3)' : 'none',
              animation: resetStage === 1 ? 'pulse-pink 1.5s infinite ease-in-out' : 'none'
            }}
            onMouseEnter={(e) => {
              if (resetStage === 0) {
                e.currentTarget.style.backgroundColor = 'rgba(255, 0, 128, 0.05)';
                e.currentTarget.style.boxShadow = 'var(--glow-pink)';
                e.currentTarget.style.borderColor = 'var(--accent-pink)';
              }
            }}
            onMouseLeave={(e) => {
              if (resetStage === 0) {
                e.currentTarget.style.backgroundColor = 'transparent';
                e.currentTarget.style.boxShadow = 'none';
                e.currentTarget.style.borderColor = 'rgba(255, 0, 128, 0.3)';
              }
            }}
          >
            <Database size={12} />
            <span>{resetStage === 1 ? 'Clear chat?' : 'New Session'}</span>
          </button>
        </div>
      </div>

      <DemoPanel isListening={isListening} />

      {/* Due Reminder Alert Banner Area */}
      {dueReminders.length > 0 && (
        <div className="cyber-panel" style={{
          background: 'rgba(255, 107, 53, 0.08)',
          borderLeft: '3px solid var(--accent-orange)',
          borderBottom: '1px solid rgba(255, 107, 53, 0.2)',
          padding: '12px 24px',
          display: 'flex',
          flexDirection: 'column',
          gap: '8px',
          flexShrink: 0
        }}>
          <div style={{
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            color: 'var(--accent-orange)',
            fontFamily: 'var(--font-nav)',
            fontSize: '12px',
            fontWeight: 'bold',
            letterSpacing: '1px'
          }}>
            <ShieldAlert size={14} />
            <span>DUE REMINDERS</span>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            {dueReminders.map(rem => (
              <div 
                key={rem.id} 
                style={{
                  display: 'flex', 
                  justifyContent: 'space-between', 
                  alignItems: 'center', 
                  flexWrap: 'wrap',
                  gap: '6px',
                  fontSize: '11px', 
                  background: 'rgba(0, 0, 0, 0.3)', 
                  padding: '6px 12px', 
                  borderRadius: '4px', 
                  border: '1px solid rgba(255, 107, 53, 0.15)' 
                }}
              >
                <span style={{ color: 'var(--text-primary)', fontFamily: 'var(--font-body)' }}>
                  {rem.title} ({rem.when})
                </span>
                <div style={{ display: 'flex', gap: '6px', flexShrink: 0 }}>
                  <button onClick={() => setReminderDone(rem.id, true)} aria-label={`Done: ${rem.title}`} style={alertButtonStyle(true)}>
                    DONE
                  </button>
                  <button onClick={() => snooze(rem.id, 10)} aria-label={`Remind me again in 10 minutes: ${rem.title}`} style={alertButtonStyle(false)}>
                    SNOOZE 10 MIN
                  </button>
                  <button onClick={() => dismiss(rem.id)} aria-label={`Dismiss: ${rem.title}`} title="Hide this alert. The reminder stays in the Agenda." style={alertButtonStyle(false)}>
                    DISMISS
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Messages Scroll Area */}
      <div style={{
        flex: 1,
        padding: '24px',
        overflowY: 'auto',
        display: 'flex',
        flexDirection: 'column',
        gap: '20px'
      }}>
        {messages.map((msg) => {
          const isJarvis = msg.sender === 'jarvis';
          return (
            <div 
              key={msg.id}
              className="message-slide-in"
              style={{
                display: 'flex',
                flexDirection: 'column',
                alignItems: isJarvis ? 'flex-start' : 'flex-end',
                maxWidth: '85%',
                alignSelf: isJarvis ? 'flex-start' : 'flex-end',
              }}
            >
              {/* Message Header */}
              <div style={{
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                marginBottom: '6px'
              }}>
                <span style={{
                  width: '6px',
                  height: '6px',
                  borderRadius: '50%',
                  backgroundColor: isJarvis ? 'var(--accent-cyan)' : 'var(--accent-pink)',
                  boxShadow: isJarvis ? 'var(--glow-cyan)' : 'var(--glow-pink)',
                  display: 'inline-block'
                }} />
                <span style={{
                  fontFamily: 'var(--font-header)',
                  fontSize: '11px',
                  fontWeight: '600',
                  color: isJarvis ? 'var(--accent-cyan)' : 'var(--accent-pink)',
                  letterSpacing: '1.5px',
                  textTransform: 'uppercase'
                }}>
                  {isJarvis ? 'JARVIS' : 'USER'}
                </span>
              </div>

              {/* Message Bubble */}
              <div 
                className={isJarvis ? "cyber-panel" : "cyber-panel cyber-panel-pink"}
                style={{
                  padding: '18px 24px',
                  borderRadius: '6px',
                  fontSize: '14px',
                  lineHeight: '1.7',
                  color: 'var(--text-primary)',
                  letterSpacing: '0.2px',
                  whiteSpace: 'pre-wrap',
                  borderLeft: isJarvis ? 'none' : '1px solid rgba(255, 0, 128, 0.4)',
                  backgroundColor: isJarvis ? 'rgba(10, 15, 30, 0.5)' : 'rgba(255, 0, 128, 0.03)',
                  border: isJarvis ? '1px solid var(--border-muted)' : '1px solid rgba(255, 0, 128, 0.15)'
                }}
              >
                {isJarvis && msg.action_taken && (
                  <ActionCard actionTaken={msg.action_taken} />
                )}
                {msg.sender === 'user' ? msg.text : splitBold(msg.text).map((part, i) => (part.bold ? <strong key={i}>{part.text}</strong> : part.text))}
                {msg.confirm && <ConfirmCard card={msg.confirm} onAnswer={isYes => answerCard(msg.id, msg.confirm, isYes)} />}
                {isJarvis && msg.model && (
                  <div style={{ marginTop: '10px', fontSize: '11px', lineHeight: 1.4, color: 'var(--text-secondary)' }}>
                    {msg.model === 'offline' ? 'Answered without AI' : msg.model}
                    {msg.localOnly && ' · stays on this computer'}
                  </div>
                )}
              </div>
            </div>
          );
        })}

        {/* Real-time Agent Execution Horizontal Progress Indicator */}
        {isThinking && (
          <div style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'flex-start',
            alignSelf: 'flex-start',
            width: '100%',
            maxWidth: '480px',
            gap: '8px'
          }}>
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: '6px'
            }}>
              <span style={{
                width: '6px',
                height: '6px',
                borderRadius: '50%',
                backgroundColor: 'var(--accent-cyan)',
                boxShadow: 'var(--glow-cyan)',
                display: 'inline-block',
                animation: 'pulse-cyan 1.5s infinite ease-in-out'
              }} />
              <span style={{
                fontFamily: 'var(--font-header)',
                fontSize: '11px',
                fontWeight: '600',
                color: 'var(--text-primary)',
                letterSpacing: '1px',
                textTransform: 'uppercase'
              }}>
                JARVIS is processing...
              </span>
            </div>
            
            <div 
              style={{
                width: '100%',
                backgroundColor: 'rgba(255, 255, 255, 0.05)',
                border: '1px solid var(--border-muted)',
                borderRadius: '4px',
                padding: '12px 16px',
                backdropFilter: 'blur(12px)',
                display: 'flex',
                flexDirection: 'column',
                gap: '8px'
              }}
            >
              <div style={{
                display: 'flex',
                justifyContent: 'space-between',
                fontSize: '10px',
                fontFamily: 'var(--font-mono)',
                color: 'var(--text-secondary)',
                textTransform: 'uppercase',
                letterSpacing: '0.5px'
              }}>
                <span>{executionState}</span>
                <span style={{ color: 'var(--accent-cyan)' }}>{stagePercentages[executionState] || 100}%</span>
              </div>
              
              {/* Progress track */}
              <div style={{
                height: '4px',
                width: '100%',
                backgroundColor: 'rgba(255, 255, 255, 0.1)',
                borderRadius: '2px',
                overflow: 'hidden',
                position: 'relative'
              }}>
                {/* Progress bar fill */}
                <div style={{
                  height: '100%',
                  width: `${stagePercentages[executionState] || 100}%`,
                  backgroundColor: 'var(--accent-cyan)',
                  boxShadow: 'var(--glow-cyan)',
                  borderRadius: '2px',
                  transition: 'width 0.4s ease-out',
                  position: 'relative',
                  backgroundImage: 'linear-gradient(90deg, var(--accent-cyan), var(--accent-pink))'
                }} />
              </div>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Bottom Interface Bar */}
      <div style={{
        padding: '16px 24px',
        borderTop: '1px solid var(--border-muted)',
        background: 'rgba(5, 8, 16, 0.9)',
        flexShrink: 0
      }}>
        {/* Quick Prompts */}
        {messages.length <= 1 && !isThinking && (
          <div style={{
            display: 'flex',
            gap: '8px',
            marginBottom: '12px',
            flexWrap: 'wrap'
          }}>
            {quickPrompts.map((p, idx) => (
              <button 
                key={idx}
                onClick={() => setInput(p.text)}
                style={{
                  background: 'rgba(0, 212, 255, 0.05)',
                  border: '1px solid rgba(0, 212, 255, 0.15)',
                  color: 'var(--accent-cyan)',
                  fontSize: '10px',
                  fontFamily: 'var(--font-nav)',
                  padding: '4px 10px',
                  borderRadius: '3px',
                  cursor: 'pointer',
                  transition: 'all 0.2s',
                  fontWeight: '600'
                }}
                onMouseEnter={(e) => {
                  e.currentTarget.style.borderColor = 'var(--accent-cyan)';
                  e.currentTarget.style.boxShadow = 'var(--glow-cyan)';
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.borderColor = 'rgba(0, 212, 255, 0.15)';
                  e.currentTarget.style.boxShadow = 'none';
                }}
              >
                {p.text}
              </button>
            ))}
          </div>
        )}

        {isListening && (
          <div role="status" style={{ fontSize: '11px', color: 'var(--text-secondary)', margin: '0 0 8px 4px' }}>
            Listening. Your browser turns speech into text; Chrome sends the sound to Google for that.
          </div>
        )}

        {voiceError && (
          <div role="alert" style={{
            color: 'var(--accent-pink)',
            fontSize: '11px',
            fontFamily: 'var(--font-mono)',
            margin: '0 0 8px 4px',
            letterSpacing: '0.5px',
            display: 'flex',
            alignItems: 'center',
            gap: '6px'
          }}>
            <span style={{ display: 'inline-block', width: '6px', height: '6px', backgroundColor: 'var(--accent-pink)', borderRadius: '50%' }}></span>
            {voiceError}
          </div>
        )}

        {/* Input Form */}
        <form onSubmit={handleSend} className="chat-form" style={{ display: 'flex', gap: '10px' }}>
          <input 
            type="text"
            value={input}
            aria-label="Message to JARVIS"
            onChange={(e) => setInput(e.target.value)}
            disabled={isThinking || isListening}
            placeholder={isListening ? 'Listening... Speak now.' : (isThinking ? 'JARVIS is thinking...' : 'Ask JARVIS anything...')}
            style={{
              flex: 1,
              background: 'rgba(0, 0, 0, 0.4)',
              border: '1px solid var(--border-muted)',
              borderRadius: '4px',
              padding: '12px 16px',
              color: 'var(--text-primary)',
              fontFamily: 'var(--font-body)',
              fontSize: '13px',
              outline: 'none',
              transition: 'all 0.3s ease',
            }}
            onFocus={(e) => {
              e.currentTarget.style.borderColor = 'var(--accent-cyan)';
              e.currentTarget.style.boxShadow = '0 0 10px rgba(0, 212, 255, 0.15)';
            }}
            onBlur={(e) => {
              e.currentTarget.style.borderColor = 'var(--border-muted)';
              e.currentTarget.style.boxShadow = 'none';
            }}
          />
          {isSpeaking && (
            <button type="button" onClick={() => { stopSpeaking(); listenAgain(); }} aria-label="Stop reading aloud" title="Stop reading aloud" style={voiceButtonStyle(true)}>
              <VolumeX size={16} />
            </button>
          )}
          {isSupported && (
            <button
              type="button"
              onClick={() => { stopSpeaking(); toggleHandsFree(); }}
              disabled={isThinking && !isHandsFree}
              aria-pressed={isHandsFree}
              aria-label="Hands-free"
              title={isHandsFree ? 'Hands-free is on. Say "stop" or click to end it.' : 'Hands-free: listen again after each answer'}
              style={voiceButtonStyle(isHandsFree)}
            >
              <Headphones size={16} />
            </button>
          )}
          <button 
            type="button"
            onClick={toggleListening}
            aria-label={isListening ? 'Stop listening' : 'Speak'}
            disabled={isThinking}
            style={{
              background: isListening ? 'rgba(255, 0, 128, 0.15)' : 'rgba(255, 255, 255, 0.05)',
              border: isListening ? '1px solid var(--accent-pink)' : '1px solid var(--border-muted)',
              color: isListening ? 'var(--accent-pink)' : 'var(--text-secondary)',
              padding: '0 12px',
              borderRadius: '4px',
              cursor: isThinking ? 'not-allowed' : 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              transition: 'all 0.3s ease',
              boxShadow: isListening ? 'var(--glow-pink)' : 'none',
            }}
            title={isListening ? "Listening... Speak now. Tap to stop." : isSupported ? "Voice Input" : "Voice Input (Unsupported in this browser)"}
          >
            {!isSupported ? (
              <MicOff size={16} />
            ) : isListening ? (
              <Mic size={16} className="mic-listening" />
            ) : (
              <Mic size={16} />
            )}
          </button>
          <button 
            type="submit"
            aria-label="Send"
            disabled={isThinking || isListening || !input.trim()}
            style={{
              background: input.trim() && !isListening ? 'var(--accent-cyan)' : 'rgba(0, 212, 255, 0.1)',
              color: '#000',
              border: 'none',
              padding: '0 20px',
              borderRadius: '4px',
              cursor: input.trim() && !isListening ? 'pointer' : 'not-allowed',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              transition: 'all 0.2s',
              boxShadow: input.trim() && !isListening ? 'var(--glow-cyan)' : 'none',
            }}
            onMouseEnter={(e) => {
              if (input.trim() && !isListening) {
                e.currentTarget.style.filter = 'brightness(1.1)';
              }
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.filter = 'none';
            }}
          >
            <Send size={16} style={{ color: '#050810', strokeWidth: 2.5 }} />
          </button>
        </form>
      </div>
    </div>
  );
}
