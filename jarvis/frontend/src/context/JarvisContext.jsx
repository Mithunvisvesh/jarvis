import { useState, useEffect, useRef, useCallback } from 'react';
import {
  getReminders,
  createReminder,
  editReminder,
  updateReminderStatus,
  snoozeReminder,
  dismissReminder,
  deleteReminder,
  getMemories,
  deleteMemory,
  getDueReminders,
  getMissions,
  toggleMissionTask as toggleMissionTaskApi,
  deleteMission as deleteMissionApi,
  getSystemStats,
  getWelcome,
  wipeDatabaseApi,
  wipeMemoriesApi,
  loadDemoDataApi,
  getBriefing,
  confirmCard,
  cancelCard
} from '../services/api';
import { askJarvis, historyFor } from '../services/chat';
import { speak, stopSpeech } from '../services/speech';
import { showDesktopAlert } from '../services/alerts';
import { JarvisContext } from './useJarvis';

const DEFAULT_GREETING = 'Hi, Mithun.\n\nWhat can I do for you today?';
const NO_READINGS = { cpuLoad: null, ramLoad: null, diskLoad: null, gpuLoad: null, temperature: null };

const newId = () => window.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`;

const welcomeMessage = (text = DEFAULT_GREETING) => ({
  id: `init-${newId()}`,
  sender: 'jarvis',
  text,
  timestamp: new Date()
});

export function JarvisProvider({ children }) {
  const [messages, setMessages] = useState(() => {
    try {
      const stored = window.localStorage.getItem('jarvis_chat_session');
      if (stored) {
        const parsed = JSON.parse(stored);
        if (Array.isArray(parsed) && parsed.length > 0) {
          return parsed.map(msg => ({
            ...msg,
            timestamp: msg.timestamp ? new Date(msg.timestamp) : new Date()
          }));
        }
      }
    } catch (e) {
      console.error("Failed to hydrate chat session from localStorage:", e);
    }
    return [welcomeMessage()];
  });

  const [currentRequestEvents, setCurrentRequestEvents] = useState([]);

  // Serialize messages to localStorage whenever they change
  useEffect(() => {
    try {
      window.localStorage.setItem('jarvis_chat_session', JSON.stringify(messages));
    } catch (e) {
      console.error("Failed to save chat session to localStorage:", e);
    }
  }, [messages]);

  const [isThinking, setIsThinking] = useState(false);
  const [isDeveloperMode, setIsDeveloperMode] = useState(false);
  const [executionState, setExecutionState] = useState('Idle');
  const [isConnected, setIsConnected] = useState(true);
  
  const [ttsEnabled, setTtsEnabled] = useState(() => {
    try {
      return localStorage.getItem('jarvis_tts_enabled') === 'true';
    } catch {
      return false;
    }
  });

  const selectedVoiceRef = useRef(null);

  useEffect(() => {
    if (typeof window === 'undefined' || !window.speechSynthesis) return;

    const updateVoices = () => {
      const voices = window.speechSynthesis.getVoices();
      const preferred = voices.find(v =>
        v.name.includes('Google') || v.name.includes('Samantha') || v.name.includes('Daniel')
      );
      if (preferred) {
        selectedVoiceRef.current = preferred;
      }
    };

    updateVoices();
    if (window.speechSynthesis.onvoiceschanged !== undefined) {
      window.speechSynthesis.onvoiceschanged = updateVoices;
    }
  }, []);

  const [isSpeaking, setIsSpeaking] = useState(false);

  const stopSpeaking = useCallback(() => {
    stopSpeech();
    setIsSpeaking(false);
  }, []);

  /** Reads a reply aloud when voice output is on. Calls onDone afterwards, also when nothing was said. */
  const speakText = useCallback((text, onDone = () => {}) => {
    if (!ttsEnabled || !window.speechSynthesis) {
      onDone();
      return;
    }
    setIsSpeaking(true);
    speak(text, selectedVoiceRef.current, () => {
      setIsSpeaking(false);
      onDone();
    });
  }, [ttsEnabled]);

  const setTtsEnabledPersisted = (value) => {
    setTtsEnabled(value);
    try {
      localStorage.setItem('jarvis_tts_enabled', String(value));
    } catch { /* the choice just isn't remembered */ }
    if (!value) stopSpeaking();
  };
  
  const [telemetry, setTelemetry] = useState(NO_READINGS);

  const [reminders, setReminders] = useState([]);
  const [memories, setMemories] = useState([]);
  const [dueReminders, setDueReminders] = useState([]);
  const [missions, setMissions] = useState([]);
  const [timelineEvents, setTimelineEvents] = useState([
    {
      id: 'init-evt',
      type: 'system',
      message: 'JARVIS page opened.',
      timestamp: new Date()
    }
  ]);

  // Log a new timeline activity event
  const addTimelineEvent = useCallback((type, message) => {
    setTimelineEvents(prev => [
      {
        id: `evt-${Date.now()}-${Math.random().toString(36).substr(2, 5)}`,
        type,
        message,
        timestamp: new Date()
      },
      ...prev
    ].slice(0, 100));
  }, []);

  const [problem, setProblem] = useState(null);
  // Goes up when the chat is cleared, so a late answer can't land in the new chat
  const chatNumberRef = useRef(0);
  // The server handles one message at a time per chat. A new chat need not wait for the old one.
  const chatIdRef = useRef(null);

  /** Runs a server call the page makes by itself. Returns null when it fails. */
  const attempt = useCallback(async (call) => {
    try {
      const result = await call();
      setIsConnected(true);
      return result;
    } catch (err) {
      if (err.offline) setIsConnected(false);
      console.error(err);
      return null;
    }
  }, []);

  /** Runs something the user clicked. When it fails, the reason is shown. */
  const act = async (call) => {
    try {
      const result = await call();
      setProblem(null);
      setIsConnected(true);
      return result;
    } catch (err) {
      if (err.offline) setIsConnected(false);
      setProblem(err.message);
      return null;
    }
  };

  // What is on screen stays there when the server can't be reached
  const fetchReminders = useCallback(async () => {
    const data = await attempt(getReminders);
    if (!Array.isArray(data)) return;
    setReminders(data.map(item => ({
      id: item.id,
      text: item.title,
      time: item.when,
      completed: item.completed,
      state: item.state,
      dueAt: item.due_at
    })));
  }, [attempt]);

  const fetchMemories = useCallback(async () => {
    const data = await attempt(getMemories);
    if (Array.isArray(data?.facts)) setMemories(data.facts);
  }, [attempt]);

  const fetchMissions = useCallback(async () => {
    const data = await attempt(getMissions);
    if (Array.isArray(data)) setMissions(data);
  }, [attempt]);

  const refreshStores = useCallback(
    () => Promise.all([fetchReminders(), fetchMemories(), fetchMissions()]),
    [fetchReminders, fetchMemories, fetchMissions]
  );

  const removeMemory = async (id) => {
    if (await act(() => deleteMemory(id))) addTimelineEvent('memory', 'Memory deleted');
    await fetchMemories();
  };

  // Toggle a task in a mission
  const toggleMissionTask = async (missionId, taskId) => {
    // Optimistically toggle task in local state for instant UI responsiveness
    setMissions(prevMissions =>
      prevMissions.map(m => m.id !== missionId ? m : {
        ...m,
        tasks: m.tasks.map(t => t.id === taskId ? { ...t, completed: !t.completed } : t)
      })
    );
    if (await act(() => toggleMissionTaskApi(missionId, taskId))) {
      addTimelineEvent('system', 'Mission task status updated');
    }
    await fetchMissions();
  };

  const removeMission = async (missionId) => {
    if (await act(() => deleteMissionApi(missionId))) addTimelineEvent('system', 'Mission deleted');
    await fetchMissions();
  };

  /** Shows the greeting for the current state of the agenda and missions, if the chat starts with one. */
  const fetchWelcome = useCallback(async () => {
    const data = await attempt(getWelcome);
    if (!data?.greeting) return;
    setMessages(prev => String(prev[0]?.id).startsWith('init')
      ? [{ ...prev[0], text: data.greeting }, ...prev.slice(1)]
      : prev);
  }, [attempt]);

  /** Adds today's briefing to the chat, the first time Jarvis is opened each day. */
  const showDailyBriefing = useCallback(async () => {
    const today = new Date().toDateString();
    if (localStorage.getItem('jarvis_briefing_day') === today) return;
    const briefing = await attempt(getBriefing);
    if (!briefing || localStorage.getItem('jarvis_briefing_day') === today) return;
    localStorage.setItem('jarvis_briefing_day', today);
    if (briefing.is_empty) return;
    setMessages(prev => [
      ...prev,
      { id: newId(), sender: 'jarvis', text: briefing.message, timestamp: new Date(), model: 'offline', localOnly: true }
    ]);
  }, [attempt]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- first load: the state is set after the server answers
    refreshStores();
    fetchWelcome();
    showDailyBriefing();
  }, [refreshStores, fetchWelcome, showDailyBriefing]);

  // Real readings, only while the page is visible
  useEffect(() => {
    const read = async () => {
      if (document.hidden) return;
      setTelemetry(await attempt(getSystemStats) || NO_READINGS);
    };
    read();
    const timer = setInterval(read, 5000);
    return () => clearInterval(timer);
  }, [attempt]);

  const playNotificationSound = () => {
    try {
      const AudioContext = window.AudioContext || window.webkitAudioContext;
      if (!AudioContext) return;
      const ctx = new AudioContext();

      // First beep
      const osc1 = ctx.createOscillator();
      const gain1 = ctx.createGain();
      osc1.type = 'sine';
      osc1.frequency.setValueAtTime(880, ctx.currentTime);
      gain1.gain.setValueAtTime(0.05, ctx.currentTime);
      gain1.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.15);
      osc1.connect(gain1);
      gain1.connect(ctx.destination);
      osc1.start(ctx.currentTime);
      osc1.stop(ctx.currentTime + 0.15);

      // Second beep (slightly higher pitch, slightly delayed)
      const osc2 = ctx.createOscillator();
      const gain2 = ctx.createGain();
      osc2.type = 'sine';
      osc2.frequency.setValueAtTime(1200, ctx.currentTime + 0.1);
      gain2.gain.setValueAtTime(0.05, ctx.currentTime + 0.1);
      gain2.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.25);
      osc2.connect(gain2);
      gain2.connect(ctx.destination);
      osc2.start(ctx.currentTime + 0.1);
      osc2.stop(ctx.currentTime + 0.25);
    } catch (e) {
      console.warn("Failed to play notification sound:", e);
    }
  };

  // Periodic Polling for Due Reminders
  const announcedRef = useRef(new Set());
  const checkDueReminders = useCallback(async () => {
    const due = await attempt(getDueReminders);
    if (!Array.isArray(due)) return;
    setDueReminders(due);
    const fresh = due.filter(item => !announcedRef.current.has(`${item.id} ${item.due_at}`));
    if (fresh.length === 0) return;
    fresh.forEach(item => {
      announcedRef.current.add(`${item.id} ${item.due_at}`);
      addTimelineEvent('reminder', `REMINDER DUE: "${item.title}"`);
    });
    showDesktopAlert(fresh);
    playNotificationSound();
    fetchReminders();
  }, [attempt, fetchReminders, addTimelineEvent]);

  useEffect(() => {
    // Check initially and then every 10 seconds
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the state is set after the server answers
    checkDueReminders();
    const interval = setInterval(checkDueReminders, 10000);
    return () => clearInterval(interval);
  }, [checkDueReminders]);

  const refreshReminders = () => Promise.all([fetchReminders(), checkDueReminders()]);

  /** Adds a reminder. Returns null, or the reason why it was not saved. */
  /** Adds a reminder, or changes the one with this ID. Returns null, or the reason why it was refused. */
  const saveReminder = async (text, when, id = null) => {
    try {
      const saved = id ? await editReminder(id, text, when) : await createReminder(text, when);
      addTimelineEvent('reminder', `${id ? 'Changed' : 'Created'} reminder: "${saved.title}", ${saved.when}`);
      return null;
    } catch (err) {
      return err.message;
    } finally {
      await refreshReminders();
    }
  };

  const setReminderDone = async (id, done) => {
    if (await act(() => updateReminderStatus(id, done ? 'completed' : 'pending'))) {
      addTimelineEvent('reminder', done ? 'Reminder done' : 'Reminder opened again');
    }
    await refreshReminders();
  };

  const toggleReminder = (id) => {
    const target = reminders.find(r => r.id === id);
    return target && setReminderDone(id, !target.completed);
  };

  const snooze = async (id, minutes) => {
    if (await act(() => snoozeReminder(id, minutes))) addTimelineEvent('reminder', `Reminder snoozed for ${minutes} minutes`);
    await refreshReminders();
  };

  const dismiss = async (id) => {
    await act(() => dismissReminder(id));
    await refreshReminders();
  };

  const removeReminder = async (id) => {
    if (await act(() => deleteReminder(id))) addTimelineEvent('reminder', 'Reminder deleted');
    await refreshReminders();
  };

  /** Shows the progress of an answer: the stage, the timeline and the text so far. */
  const showEvent = (event, replyId, chatNumber) => {
    if (chatNumber !== chatNumberRef.current) return;
    const data = event.payload?.data || {};
    if (event.event_type !== 'HEARTBEAT') setCurrentRequestEvents(prev => [...prev, event]);
    switch (event.event_type) {
      case 'THINKING':
      case 'INTENT_DETECTED':
        setExecutionState('Analyzing Request');
        break;
      case 'ROUTING':
        setExecutionState('Routing Intent');
        addTimelineEvent('system', `Routing intent resolved: [${data.route}]`);
        break;
      case 'TOOL_START':
        setExecutionState('Running System Tools');
        addTimelineEvent('system', `Invoking tool: ${data.tool}`);
        break;
      case 'MEMORY_STORE':
      case 'MEMORY_RECALL':
      case 'REMINDER_CREATE':
      case 'MISSION_CREATE':
        setExecutionState('Running System Tools');
        break;
      case 'MEMORY_STORED':
        addTimelineEvent('memory', 'Memory saved');
        break;
      case 'REMINDER_CREATED':
        addTimelineEvent('reminder', 'Reminder saved');
        break;
      case 'MISSION_CREATED':
        addTimelineEvent('system', 'Mission saved');
        break;
      case 'RESPONSE_SYNTHESIS':
        setExecutionState('Synthesizing Response');
        break;
      case 'PARTIAL_TEXT':
        setMessages(prev => {
          const last = prev[prev.length - 1];
          return last?.id === replyId
            ? [...prev.slice(0, -1), { ...last, text: last.text + data.text }]
            : [...prev, { id: replyId, sender: 'jarvis', text: data.text, timestamp: new Date(), failed: true }]; // unfinished: kept out of the history until the whole answer is there
        });
        break;
      default:
        break;
    }
  };

  // Handler to send message to FastAPI
  const sendMessage = async (text) => {
    if (!text.trim() || isThinking) return;

    const messageId = newId();
    const replyId = `reply-${messageId}`;
    const history = historyFor(messages);
    const chatNumber = chatNumberRef.current;

    setMessages(prev => [...prev, { id: messageId, sender: 'user', text, timestamp: new Date(), failed: true }]);
    chatIdRef.current ??= newId();
    setIsThinking(true);
    addTimelineEvent('user', `Query submitted: "${text}"`);
    setExecutionState('Analyzing Request');
    setCurrentRequestEvents([]); // Reset events for new request

    let reply;
    try {
      const answer = await askJarvis({
        text,
        messageId,
        chatId: chatIdRef.current,
        history,
        onEvent: event => showEvent(event, replyId, chatNumber),
        // The answer arrives whole after a cut, so the half that was shown goes
        onRetry: () => setMessages(prev => prev.filter(msg => msg.id !== replyId))
      });
      setIsConnected(true);
      reply = {
        text: answer.message,
        action_taken: answer.action_taken || null,
        localOnly: Boolean(answer.local_only),
        model: answer.model || 'offline',
        confirm: answer.confirm || null,
        failed: answer.status !== 'success'
      };
    } catch (err) {
      if (err.offline) setIsConnected(false);
      reply = { text: err.message, failed: true };
    }

    if (chatNumber !== chatNumberRef.current) {
      await refreshStores();
      return;
    }

    setMessages(prev => [
      ...prev
        .filter(msg => msg.id !== replyId)
        .map(msg => msg.id === messageId ? { ...msg, localOnly: reply.localOnly, failed: reply.failed } : msg),
      { id: replyId, sender: 'jarvis', timestamp: new Date(), ...reply }
    ]);
    setExecutionState('Completed');
    setIsThinking(false);
    setTimeout(() => setExecutionState('Idle'), 2000);
    await Promise.all([refreshStores(), checkDueReminders()]);
  };

  /** The user's answer to a Delete or Open card. */
  const answerCard = async (messageId, card, isYes) => {
    const result = await act(() => isYes ? confirmCard(card.id) : cancelCard(card.id));
    if (isYes && !result) return;
    const isOpen = card.kind === 'open';
    const outcome = !isYes ? (isOpen ? 'Not opened.' : 'Kept.') : isOpen ? 'Opened.' : result.deleted ? 'Deleted.' : 'It was already gone.';
    setMessages(prev => prev.map(msg => msg.id === messageId ? { ...msg, confirm: { ...card, outcome } } : msg));
    await Promise.all([refreshStores(), checkDueReminders()]);
  };

  /** Starts a new chat. Memories, missions and reminders stay. */
  const startNewSession = () => {
    chatNumberRef.current += 1;
    chatIdRef.current = null;
    stopSpeaking();
    window.localStorage.removeItem('jarvis_chat_session');
    setMessages([welcomeMessage()]);
    setIsThinking(false);
    setExecutionState('Idle');
    setCurrentRequestEvents([]);
    addTimelineEvent('system', 'New chat started. Memories, missions and reminders were kept.');
    fetchWelcome();
  };

  /** Runs one of the whole-store actions. Returns null, or the reason why it failed. */
  const storeAction = async (call, message) => {
    try {
      const result = await call();
      addTimelineEvent('system', `${message}${result.backup ? ' A backup is in data/backups.' : ''}`);
      return null;
    } catch (err) {
      return err.message;
    } finally {
      await Promise.all([refreshStores(), checkDueReminders()]);
    }
  };

  const wipeDatabase = async () => {
    const problem = await storeAction(wipeDatabaseApi, 'All memories, missions, reminders and traces were deleted.');
    if (!problem) startNewSession();
    return problem;
  };

  const wipeMemories = () => storeAction(wipeMemoriesApi, 'All memories were deleted.');

  const loadDemoData = () => storeAction(loadDemoDataApi, 'Demo data loaded: 6 facts, 1 mission, 3 reminders.');

  return (
    <JarvisContext.Provider value={{
      messages,
      isThinking,
      executionState,
      telemetry,
      reminders,
      memories,
      dueReminders,
      timelineEvents,
      isConnected,
      isDeveloperMode,
      setIsDeveloperMode,
      ttsEnabled,
      setTtsEnabledPersisted,
      speakText,
      isSpeaking,
      stopSpeaking,
      currentRequestEvents,
      sendMessage,
      saveReminder,
      toggleReminder,
      removeReminder,
      removeMemory,
      setReminderDone,
      snooze,
      dismiss,
      addTimelineEvent,
      wipeDatabase,
      wipeMemories,
      loadDemoData,
      startNewSession,
      problem,
      setProblem,
      answerCard,
      missions,
      toggleMissionTask,
      removeMission
    }}>
      {children}
    </JarvisContext.Provider>
  );
}
