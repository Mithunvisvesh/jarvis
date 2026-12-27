/**
 * Sends one chat message and follows the answer.
 */
import { API_BASE_URL, request } from './api.js';

const HISTORY_LENGTH = 6;

/** The earlier messages that may be sent along. Local-only answers never are, nor the questions they answer. */
export function historyFor(messages) {
  return messages
    .filter(msg => !msg.localOnly && !msg.failed && !String(msg.id).startsWith('init'))
    .slice(-HISTORY_LENGTH)
    .map(msg => ({ role: msg.sender === 'user' ? 'user' : 'assistant', text: msg.text }));
}

/** Reads server-sent events and calls onEvent for each. Returns the final answer, or null if the stream was cut. */
export async function readStream(body, onEvent) {
  const reader = body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';
  let answer = null;
  while (true) {
    const { value, done } = await reader.read();
    if (done) return answer;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop(); // keep last incomplete line
    for (const line of lines) {
      if (!line.startsWith('data: ')) continue;
      const event = JSON.parse(line.slice(6));
      onEvent(event);
      if (event.event_type === 'COMPLETE') answer = event.payload.data;
    }
  }
}

/**
 * Returns the final answer. If the stream is cut, the same message is sent again with the
 * same ID: the server then returns the answer it already has instead of acting twice.
 */
export async function askJarvis({ text, messageId, chatId, history, onEvent, onRetry }) {
  const message = {
    prompt: text,
    user_id: 'user_01',
    session_id: chatId,
    message_id: messageId,
    recent_messages: history,
  };
  try {
    const response = await fetch(`${API_BASE_URL}/api/chat/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(message),
    });
    if (response.ok && response.body) {
      const answer = await readStream(response.body, onEvent);
      if (answer) return answer;
    }
  } catch (err) {
    console.warn('The answer stream was cut. Asking for the same answer again.', err);
  }
  onRetry?.();
  return request('/api/chat', { method: 'POST', body: message });
}
