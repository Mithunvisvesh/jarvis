/**
 * Reads text aloud with the browser's own voices.
 */
const PART_LENGTH = 200;

/** Splits a reply into parts at sentence ends: browsers cut off long texts. */
export function splitForSpeech(text) {
  const plain = text
    .replace(/```[\s\S]*?```/g, ' (code) ')
    .replace(/[*_`#>]+/g, '')
    .replace(/^\s*[-•]\s+/gm, '')
    .trim();
  const parts = [];
  for (const line of plain.split(/\n+/)) {
    for (const sentence of line.match(/.+?(?:[.!?]+(?=\s|$)|$)/g) || []) {
      let rest = sentence.trim();
      while (rest.length > PART_LENGTH) {
        const space = rest.lastIndexOf(' ', PART_LENGTH);
        const end = space > 0 ? space : PART_LENGTH;
        parts.push(rest.slice(0, end).trim());
        rest = rest.slice(end).trim();
      }
      if (rest) parts.push(rest);
    }
  }
  return parts;
}

let current = 0; // goes up with every new speech, so an old one can't go on

export function stopSpeech() {
  current += 1;
  window.speechSynthesis?.cancel();
}

/** Speaks all parts. Calls onEnd(true) at the end, or onEnd(false) when the browser refuses. */
export function speak(text, voice, onEnd) {
  stopSpeech();
  const number = current;
  const parts = window.speechSynthesis ? splitForSpeech(text) : [];
  const next = (index) => {
    if (number !== current) return;
    if (index >= parts.length) {
      onEnd(true);
      return;
    }
    const utterance = new SpeechSynthesisUtterance(parts[index]);
    utterance.rate = 1.0;
    utterance.pitch = 1.0;
    utterance.volume = 0.9;
    if (voice) utterance.voice = voice;
    utterance.onend = () => next(index + 1);
    utterance.onerror = () => { if (number === current) onEnd(false); };
    window.speechSynthesis.speak(utterance);
  };
  next(0);
}
