/**
 * Desktop notifications for reminders. Off until the user turns them on.
 */
const WANTED = 'jarvis_desktop_alerts';

/** 'on', 'off', 'blocked' or 'unsupported' */
export function alertState() {
  if (typeof Notification === 'undefined') return 'unsupported';
  if (Notification.permission === 'denied') return 'blocked';
  return Notification.permission === 'granted' && localStorage.getItem(WANTED) === 'true' ? 'on' : 'off';
}

/** Switches the alerts, asking the browser for permission when needed. Returns the new state. */
export async function setAlertsWanted(wanted) {
  if (typeof Notification === 'undefined') return 'unsupported';
  if (wanted && Notification.permission === 'default') await Notification.requestPermission();
  localStorage.setItem(WANTED, String(wanted));
  return alertState();
}

/** Only when Jarvis is not in front: on the page, the reminder is already on screen. */
export function showDesktopAlert(reminders) {
  if (alertState() !== 'on' || !document.hidden) return;
  for (const reminder of reminders) {
    try {
      const alert = new Notification(reminder.title, {
        body: `Reminder, ${reminder.when}`,
        tag: `${reminder.id} ${reminder.due_at}`,
      });
      alert.onclick = () => {
        window.focus();
        alert.close();
      };
    } catch (err) {
      console.warn('The browser refused the notification.', err);
    }
  }
}
