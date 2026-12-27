import { useState } from 'react';
import { useJarvis } from './useJarvis';

/** The form that adds or changes a reminder. It stays open with the reason when the server refuses the reminder. */
export function useReminderForm() {
  const { saveReminder } = useJarvis();
  const [editedId, setEditedId] = useState(null);
  const [isOpen, setIsOpen] = useState(false);
  const [text, setText] = useState('');
  const [time, setTime] = useState('');
  const [problem, setProblem] = useState(null);
  const [isSaving, setIsSaving] = useState(false);

  const close = () => {
    setText('');
    setTime('');
    setEditedId(null);
    setProblem(null);
    setIsOpen(false);
  };

  const submit = async (e) => {
    e.preventDefault();
    if (!text.trim() || isSaving) return;
    setIsSaving(true);
    const refused = await saveReminder(text, time, editedId);
    setIsSaving(false);
    setProblem(refused);
    if (refused) return;
    close();
  };

  const toggle = () => {
    if (isOpen) close();
    else setIsOpen(true);
  };

  /** Opens the form for a saved reminder. An empty time keeps the one it has. */
  const edit = (reminder) => {
    setText(reminder.text);
    setTime('');
    setEditedId(reminder.id);
    setProblem(null);
    setIsOpen(true);
  };

  return { isOpen, isEditing: editedId !== null, toggle, edit, text, setText, time, setTime, problem, isSaving, submit };
}
