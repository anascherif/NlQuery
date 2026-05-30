'use client';

import { useEffect, useRef } from 'react';
import { motion, useReducedMotion, useScroll, useTransform } from 'framer-motion';

/**
 * Full-viewport animated "IT / cyber" background:
 *  - aurora gradient base (via .animated-bg)
 *  - canvas matrix-style data rain of SQL tokens
 *  - perspective grid floor + drifting neon glow blobs
 *  - subtle scanline overlay
 *
 * Honours prefers-reduced-motion and adds a gentle parallax on scroll.
 */

const RAIN_GLYPHS =
  'SELECT FROM WHERE JOIN GROUP BY ORDER LIMIT 01101001 WITH AS ON AND ∑ Σ { } ; * = > < δ λ φ';

function MatrixRain() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const glyphs = RAIN_GLYPHS.split(' ').filter(Boolean);
    const fontSize = 16;
    let columns = 0;
    let drops: number[] = [];
    let dpr = 1;

    const setup = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = window.innerWidth * dpr;
      canvas.height = window.innerHeight * dpr;
      canvas.style.width = `${window.innerWidth}px`;
      canvas.style.height = `${window.innerHeight}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      columns = Math.ceil(window.innerWidth / (fontSize * 2));
      drops = Array.from({ length: columns }, () =>
        Math.floor((Math.random() * -window.innerHeight) / fontSize),
      );
    };

    setup();

    let animationId = 0;
    let last = 0;
    const frameInterval = 1000 / 18; // throttle for a calmer cadence

    const draw = (time: number) => {
      animationId = requestAnimationFrame(draw);
      if (time - last < frameInterval) return;
      last = time;

      ctx.fillStyle = 'rgba(10, 10, 14, 0.12)';
      ctx.fillRect(0, 0, window.innerWidth, window.innerHeight);

      ctx.font = `${fontSize}px "Geist Mono", monospace`;
      for (let i = 0; i < drops.length; i++) {
        const text = glyphs[Math.floor(Math.random() * glyphs.length)];
        const x = i * fontSize * 2;
        const y = drops[i] * fontSize;

        // Leading glyph glows brighter for a comet-tail feel.
        ctx.fillStyle = 'rgba(140, 245, 255, 0.95)';
        ctx.fillText(text, x, y);
        ctx.fillStyle = 'rgba(0, 217, 255, 0.4)';
        ctx.fillText(text, x, y - fontSize);

        if (y > window.innerHeight && Math.random() > 0.975) {
          drops[i] = 0;
        }
        drops[i]++;
      }
    };

    animationId = requestAnimationFrame(draw);
    window.addEventListener('resize', setup);
    return () => {
      cancelAnimationFrame(animationId);
      window.removeEventListener('resize', setup);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      className="absolute inset-0 h-full w-full opacity-40"
      aria-hidden="true"
    />
  );
}

export function CyberBackground() {
  const prefersReduced = useReducedMotion();
  const { scrollYProgress } = useScroll();
  const gridY = useTransform(scrollYProgress, [0, 1], ['0%', '24%']);
  const blobY = useTransform(scrollYProgress, [0, 1], ['0%', '-18%']);

  return (
    <div className="animated-bg fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
      {/* Drifting neon glow blobs */}
      <motion.div style={{ y: prefersReduced ? 0 : blobY }} className="absolute inset-0">
        <div className="cyber-blob absolute left-[6%] top-[12%] h-72 w-72 rounded-full bg-cyan-500/25" />
        <div className="cyber-blob absolute bottom-[14%] right-[8%] h-96 w-96 rounded-full bg-fuchsia-500/20 [animation-delay:-6s]" />
        <div className="cyber-blob absolute left-1/2 top-1/3 h-80 w-80 rounded-full bg-indigo-500/20 [animation-delay:-3s]" />
      </motion.div>

      {/* Perspective grid floor */}
      {!prefersReduced && (
        <motion.div style={{ y: gridY }} className="cyber-grid absolute inset-x-0 bottom-0 h-[70vh]" />
      )}

      {/* Matrix data rain */}
      {!prefersReduced && <MatrixRain />}

      {/* Scanline + vignette overlays */}
      <div className="cyber-scanlines pointer-events-none absolute inset-0" />
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_center,transparent_55%,rgba(0,0,0,0.55)_100%)]" />
    </div>
  );
}
