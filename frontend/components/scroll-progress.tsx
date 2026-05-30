'use client';

import { motion, useScroll, useSpring } from 'framer-motion';

/** Thin neon progress bar pinned to the top of the viewport that tracks scroll. */
export function ScrollProgress() {
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, {
    stiffness: 120,
    damping: 30,
    restDelta: 0.001,
  });

  return (
    <motion.div
      style={{ scaleX }}
      className="fixed inset-x-0 top-0 z-50 h-[3px] origin-left bg-gradient-to-r from-cyan-400 via-fuchsia-400 to-cyan-400 shadow-[0_0_12px_rgba(0,217,255,0.8)]"
      aria-hidden="true"
    />
  );
}
