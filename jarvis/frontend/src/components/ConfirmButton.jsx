import { useState, useRef, useEffect } from 'react';

/** Asks once more before it runs onConfirm. The question goes away after 4 seconds. */
export default function ConfirmButton({ icon, label, confirmLabel, onConfirm }) {
  const [isAsking, setIsAsking] = useState(false);
  const timerRef = useRef(null);

  useEffect(() => () => clearTimeout(timerRef.current), []);

  const handleClick = () => {
    clearTimeout(timerRef.current);
    if (isAsking) {
      setIsAsking(false);
      onConfirm();
    } else {
      setIsAsking(true);
      timerRef.current = setTimeout(() => setIsAsking(false), 4000);
    }
  };

  return (
    <button
      onClick={handleClick}
      style={{
        width: '100%',
        padding: '8px',
        backgroundColor: isAsking ? 'rgba(255, 0, 128, 0.15)' : 'rgba(255, 255, 255, 0.05)',
        border: isAsking ? '1px solid var(--accent-pink)' : '1px solid rgba(255, 255, 255, 0.15)',
        color: 'var(--text-primary)',
        fontSize: '10px',
        fontFamily: 'var(--font-mono)',
        fontWeight: 'bold',
        cursor: 'pointer',
        borderRadius: '4px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: '6px',
        boxShadow: isAsking ? 'var(--glow-pink)' : 'none',
        transition: 'all 0.2s'
      }}
    >
      {icon}
      {isAsking ? confirmLabel : label}
    </button>
  );
}
