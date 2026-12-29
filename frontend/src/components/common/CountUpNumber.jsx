import React, { useState, useEffect, useRef } from 'react';

/**
 * Smoothly animates a numeric display value using an ease-out expo curve.
 */
const CountUpNumber = ({ value, duration = 750, suffix = '', decimals = 0, placeholder = '—' }) => {
  const [display, setDisplay] = useState(0);
  const prevValueRef = useRef(0);

  const numericValue = typeof value === 'number' && !Number.isNaN(value) ? value : null;

  useEffect(() => {
    if (numericValue === null) return undefined;

    if (typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      prevValueRef.current = numericValue;
      setDisplay(numericValue);
      return undefined;
    }

    const startValue = prevValueRef.current;
    const delta = numericValue - startValue;
    if (delta === 0) {
      setDisplay(numericValue);
      return undefined;
    }

    let rafId = 0;
    const startTime = performance.now();

    const tick = (now) => {
      const elapsed = now - startTime;
      const progress = Math.min(1, elapsed / duration);
      // Smooth ease-out quart
      const eased = 1 - Math.pow(1 - progress, 4);
      const current = startValue + delta * eased;
      setDisplay(current);

      if (progress < 1) {
        rafId = requestAnimationFrame(tick);
      } else {
        prevValueRef.current = numericValue;
        setDisplay(numericValue);
      }
    };

    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [numericValue, duration]);

  if (numericValue === null) return <span>{placeholder}</span>;

  const formatted = decimals > 0
    ? Number(display).toFixed(decimals)
    : Math.round(display).toLocaleString();

  return (
    <span className="tabular-nums">
      {formatted}
      {suffix}
    </span>
  );
};

export default CountUpNumber;
