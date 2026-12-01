import React, { useEffect, useMemo, useRef, useState } from 'react';
import { cancelFrame, frame, motion, useMotionValue, useReducedMotion, useSpring } from 'motion/react';
import './CircularText.css';

const HOVER_SPEED = { slowDown: 0.5, speedUp: 4, pause: 0, goBonkers: 20 };
export default function CircularText({ text = '', spinDuration = 20, onHover = 'speedUp', direction = 'clockwise',
  size = 160, fontSize = 20, fontWeight = 700, color = '', startAngle = 0, repeat = 1,
  ring = false, ringColor = '', children, className = '' }) {
  const root = useRef(null);
  const [hovering, setHovering] = useState(false);
  const reduced = useReducedMotion();
  const rotation = useMotionValue(0);
  const speed = useSpring(1, { stiffness: 60, damping: 18 });
  const letters = useMemo(() => Array.from({ length: Math.max(1, Math.round(repeat)) }, () => Array.from(text)).flat(), [text, repeat]);
  useEffect(() => {
    if (reduced || !spinDuration || !root.current) return;
    const velocity = 360 / spinDuration * (direction === 'counterclockwise' ? -1 : 1);
    const spin = ({ delta }) => rotation.set((rotation.get() + Math.min(delta, 100) / 1000 * velocity * speed.get()) % 360);
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) frame.update(spin, true); else cancelFrame(spin);
    });
    observer.observe(root.current);
    return () => { observer.disconnect(); cancelFrame(spin); };
  }, [direction, reduced, rotation, speed, spinDuration]);
  return <div ref={root} className={`circular-text ${className}`} style={{ width: size, height: size, fontSize, fontWeight, color: color || undefined }}
    onPointerEnter={() => { setHovering(true); speed.set(HOVER_SPEED[onHover] ?? 1); }}
    onPointerLeave={() => { setHovering(false); speed.set(1); }}>
    <span className="circular-text__line" style={{ borderColor: ringColor || undefined, opacity: ring ? 1 : 0 }} />
    <motion.div className="circular-text__ring" role="img" aria-label={text} style={{ rotate: rotation, scale: hovering && onHover === 'goBonkers' && !reduced ? 0.8 : 1 }}>
      {letters.map((letter, i) => <span key={i} className="circular-text__letter" style={{ transform: `rotate(${startAngle + 360 / letters.length * i}deg)` }}><span>{letter}</span></span>)}
    </motion.div>
    {children && <div className="circular-text__center">{children}</div>}
  </div>;
}
