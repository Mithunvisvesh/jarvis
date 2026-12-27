import { useState, useRef, useEffect, useCallback } from 'react';

const SILENT_ROUNDS = 2;

const REASONS = {
  'not-allowed': 'Microphone permission blocked. Please allow mic access in your browser settings.',
  'service-not-allowed': 'Microphone permission blocked. Please allow mic access in your browser settings.',
  'audio-capture': 'No microphone was found.',
  'network': 'Speech network error. Chrome needs the internet to understand speech.'
};

/** Listens for one sentence at a time. In hands-free mode, listenAgain() starts the next one. */
export function useVoiceInput(onText) {
  const isSupported = Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
  const [isListening, setIsListening] = useState(false);
  const [isHandsFree, setIsHandsFree] = useState(false);
  const [voiceError, setVoiceError] = useState(null);
  const recognitionRef = useRef(null);
  const handsFreeRef = useRef(false);
  const silentRef = useRef(0);
  const startRef = useRef(null);
  const onTextRef = useRef(onText);

  useEffect(() => {
    onTextRef.current = onText;
  }, [onText]);

  const setHandsFree = useCallback((value) => {
    handsFreeRef.current = value;
    silentRef.current = 0;
    setIsHandsFree(value);
  }, []);

  const start = useCallback(() => {
    if (recognitionRef.current) return;
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) {
      setVoiceError('Voice input needs Chrome, Edge or Safari.');
      return;
    }
    const recognition = new Recognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = 'en-US';
    let heard = '';
    let failure = null;

    recognition.onstart = () => {
      setVoiceError(null);
      setIsListening(true);
    };
    recognition.onresult = (event) => {
      heard = Array.from(event.results).map(result => result[0].transcript).join('').trim();
    };
    recognition.onerror = (event) => {
      failure = event.error;
    };
    recognition.onend = () => {
      if (recognitionRef.current !== recognition) return; // the page was left
      recognitionRef.current = null;
      setIsListening(false);
      if (heard) {
        silentRef.current = 0;
        if (handsFreeRef.current && /^(?:stop|stop listening|that's all|goodbye)[.!]?$/i.test(heard)) {
          setHandsFree(false);
          return;
        }
        onTextRef.current(heard);
        return;
      }
      if (failure && failure !== 'no-speech' && failure !== 'aborted') {
        setHandsFree(false);
        setVoiceError(REASONS[failure] || `Microphone error: ${failure}`);
        return;
      }
      if (!handsFreeRef.current) {
        if (failure === 'no-speech') setVoiceError('No speech detected. Try speaking closer to the mic.');
        return;
      }
      silentRef.current += 1;
      if (silentRef.current >= SILENT_ROUNDS) {
        setHandsFree(false);
        setVoiceError('Hands-free is off again, because I heard nothing.');
      } else {
        startRef.current();
      }
    };
    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch (err) {
      recognitionRef.current = null;
      setHandsFree(false);
      setVoiceError(`Microphone error: ${err.message}`);
    }
  }, [setHandsFree]);

  useEffect(() => {
    startRef.current = start;
  }, [start]);

  const stop = useCallback(() => recognitionRef.current?.stop(), []);

  /** Switches the microphone off and forgets what it was hearing. */
  const discard = useCallback(() => {
    const recognition = recognitionRef.current;
    recognitionRef.current = null;
    recognition?.abort();
    setIsListening(false);
    setHandsFree(false);
  }, [setHandsFree]);

  const toggleHandsFree = () => {
    const turnOn = !handsFreeRef.current;
    setHandsFree(turnOn);
    if (turnOn) start();
    else stop();
  };

  const listenAgain = useCallback(() => {
    if (handsFreeRef.current) start();
  }, [start]);

  // Leaving the chat switches the microphone off
  useEffect(() => () => {
    const recognition = recognitionRef.current;
    recognitionRef.current = null;
    handsFreeRef.current = false;
    recognition?.abort();
  }, []);

  return { isSupported, isListening, isHandsFree, voiceError, start, stop, toggleHandsFree, listenAgain, discard };
}
