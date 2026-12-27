/**
 * API Service Layer for JARVIS
 */

export const API_BASE_URL = import.meta.env?.VITE_API_BASE_URL || 'http://localhost:8001';

/** Calls the back end. Throws an Error whose message is fit to show to the user. */
export async function request(path, { method = 'GET', body } = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    const error = new Error("I can't reach the Jarvis server. Check that it is running, and that this page is open at localhost:4173 or localhost:5173.");
    error.offline = true;
    throw error;
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof data?.detail === 'string' ? data.detail : `The server answered with an error (${response.status}).`);
  }
  return data;
}

// Reminders
export const getReminders = () => request('/api/reminders');
export const createReminder = (title, when) => request('/api/reminders', { method: 'POST', body: { title, when } });
export const updateReminderStatus = (id, status) => request(`/api/reminders/${id}`, { method: 'PATCH', body: { status } });
export const editReminder = (id, title, when) => request(`/api/reminders/${id}`, { method: 'PATCH', body: { title, when } });
export const snoozeReminder = (id, minutes) => request(`/api/reminders/${id}/snooze`, { method: 'POST', body: { minutes } });
export const dismissReminder = (id) => request(`/api/reminders/${id}/dismiss`, { method: 'POST' });
export const deleteReminder = (id) => request(`/api/reminders/${id}`, { method: 'DELETE' });
export const getDueReminders = () => request('/api/reminders/due');

// Memories
export const getMemories = () => request('/api/memory');
export const deleteMemory = (id) => request(`/api/memory/${id}`, { method: 'DELETE' });

// Missions
export const getMissions = () => request('/api/missions');
export const toggleMissionTask = (missionId, taskId) => request(`/api/missions/${missionId}/tasks/${taskId}/toggle`, { method: 'POST' });
export const deleteMission = (missionId) => request(`/api/missions/${missionId}`, { method: 'DELETE' });

// System
export const getSystemStats = () => request('/api/system/stats');
export const getNotesStatus = () => request('/api/notes/status');
export const getBriefing = () => request('/api/briefing');
export const getWelcome = () => request('/api/system/welcome');
export const getTraces = () => request('/api/traces');
export const getTraceDetail = (workflowId) => request(`/api/traces/${workflowId}`);

// Whole stores. The server makes a backup before each of these.
export const wipeDatabaseApi = () => request('/api/db/clear', { method: 'DELETE' });
export const wipeMemoriesApi = () => request('/api/db/memory', { method: 'DELETE' });
export const loadDemoDataApi = () => request('/api/demo/load', { method: 'POST' });

// AI
export const getAiStatus = () => request('/api/ai/status');
export const confirmCard = (cardId) => request(`/api/confirm/${cardId}`, { method: 'POST' });
export const cancelCard = (cardId) => request(`/api/confirm/${cardId}`, { method: 'DELETE' });
