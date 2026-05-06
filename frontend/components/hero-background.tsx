'use client';

import { useEffect, useRef } from 'react';
import { motion } from 'framer-motion';
import { Database, Code2, Braces, Terminal } from 'lucide-react';
import { Typewriter } from './typewriter';
import { cn } from '@/lib/utils';

interface FloatingCodeBlockProps {
  delay: number;
  duration: number;
  x: number;
  y: number;
  code: string;
}

const FloatingCodeBlock = ({ delay, duration, x, y, code }: FloatingCodeBlockProps) => {
  return (
    <motion.div
      className="absolute bg-gradient-to-br from-blue-500/10 to-purple-500/10 backdrop-blur-sm border border-blue-500/20 rounded-lg p-3 font-mono text-xs text-blue-300/80"
      initial={{ opacity: 0, y: 20 }}
      animate={{
        opacity: [0, 0.8, 0],
        y: [y, y - 100],
        x: [x, x + Math.sin(delay) * 30],
      }}
      transition={{
        duration: duration,
        delay: delay,
        repeat: Infinity,
        ease: 'easeInOut',
      }}
    >
      {code}
    </motion.div>
  );
};

const ParticleCanvas = () => {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;

    const particles: Array<{
      x: number;
      y: number;
      vx: number;
      vy: number;
      size: number;
      opacity: number;
    }> = [];

    for (let i = 0; i < 50; i++) {
      particles.push({
        x: Math.random() * canvas.width,
        y: Math.random() * canvas.height,
        vx: (Math.random() - 0.5) * 0.5,
        vy: (Math.random() - 0.5) * 0.5,
        size: Math.random() * 2 + 1,
        opacity: Math.random() * 0.5 + 0.2,
      });
    }

    let animationId: number;

    const animate = () => {
      ctx.fillStyle = 'rgba(0, 0, 0, 0.05)';
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      particles.forEach((particle, i) => {
        particle.x += particle.vx;
        particle.y += particle.vy;

        if (particle.x < 0 || particle.x > canvas.width) particle.vx *= -1;
        if (particle.y < 0 || particle.y > canvas.height) particle.vy *= -1;

        ctx.beginPath();
        ctx.arc(particle.x, particle.y, particle.size, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(59, 130, 246, ${particle.opacity})`;
        ctx.fill();

        particles.forEach((otherParticle, j) => {
          if (i === j) return;
          const dx = particle.x - otherParticle.x;
          const dy = particle.y - otherParticle.y;
          const distance = Math.sqrt(dx * dx + dy * dy);

          if (distance < 150) {
            ctx.beginPath();
            ctx.moveTo(particle.x, particle.y);
            ctx.lineTo(otherParticle.x, otherParticle.y);
            ctx.strokeStyle = `rgba(59, 130, 246, ${0.1 * (1 - distance / 150)})`;
            ctx.lineWidth = 0.5;
            ctx.stroke();
          }
        });
      });

      animationId = requestAnimationFrame(animate);
    };

    animate();

    const handleResize = () => {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    };

    window.addEventListener('resize', handleResize);
    return () => {
      window.removeEventListener('resize', handleResize);
      cancelAnimationFrame(animationId);
    };
  }, []);

  return <canvas ref={canvasRef} className="absolute inset-0 w-full h-full" />;
};

const codeSnippets = [
  'SELECT * FROM users',
  'WHERE id = 1',
  'JOIN orders ON...',
  'GROUP BY date',
  'ORDER BY name',
  'INSERT INTO...',
  'UPDATE table SET',
  'CREATE TABLE...',
];

export function HeroBackground() {
  return (
    <div className="absolute inset-0 w-full h-full overflow-hidden bg-gradient-to-br from-slate-950 via-blue-950 to-slate-900">
      <ParticleCanvas />

      <div className="absolute inset-0 opacity-30">
        {codeSnippets.map((code, i) => (
          <FloatingCodeBlock
            key={i}
            code={code}
            delay={i * 2}
            duration={15 + i * 2}
            x={Math.random() * 80 + 10}
            y={Math.random() * 80 + 10}
          />
        ))}
      </div>

      <motion.div
        className="absolute top-20 left-20"
        animate={{ rotate: 360 }}
        transition={{ duration: 20, repeat: Infinity, ease: 'linear' }}
      >
        <Database className="w-16 h-16 text-blue-500/20" />
      </motion.div>

      <motion.div
        className="absolute bottom-32 right-32"
        animate={{ rotate: -360 }}
        transition={{ duration: 25, repeat: Infinity, ease: 'linear' }}
      >
        <Code2 className="w-20 h-20 text-purple-500/20" />
      </motion.div>

      <motion.div
        className="absolute top-1/2 left-1/4"
        animate={{ y: [0, -20, 0], opacity: [0.1, 0.3, 0.1] }}
        transition={{ duration: 4, repeat: Infinity, ease: 'easeInOut' }}
      >
        <Braces className="w-24 h-24 text-cyan-500/20" />
      </motion.div>

      <motion.div
        className="absolute bottom-1/4 right-1/4"
        animate={{ y: [0, 20, 0], opacity: [0.1, 0.3, 0.1] }}
        transition={{ duration: 5, repeat: Infinity, ease: 'easeInOut', delay: 1 }}
      >
        <Terminal className="w-20 h-20 text-indigo-500/20" />
      </motion.div>

      <div className="absolute inset-0 bg-gradient-to-t from-slate-950 via-transparent to-transparent pointer-events-none" />
    </div>
  );
}

export function HeroContent() {
  return (
    <div className="relative z-10 flex items-center justify-center w-full h-full pointer-events-none">
      <div className="text-center space-y-6 px-4">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8 }}
        >
          <h1 className="text-6xl md:text-8xl font-black bg-gradient-to-r from-cyan-400 via-blue-400 to-purple-400 bg-clip-text text-transparent">
            NLQuery
          </h1>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.2 }}
          className="text-xl md:text-3xl text-blue-300"
        >
          <Typewriter
            text={[
              'Transform natural language to SQL',
              'Query databases with plain English',
              'AI-powered SQL generation',
              'Simplify database interactions',
            ]}
            speed={70}
            waitTime={2000}
            deleteSpeed={40}
            cursorChar="_"
            className="font-mono"
          />
        </motion.div>

        <motion.p
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.4 }}
          className="text-lg md:text-xl text-slate-400 max-w-2xl mx-auto"
        >
          Convert your questions into powerful SQL queries with confidence scoring and AI guardrails
        </motion.p>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.6 }}
          className="flex gap-4 justify-center mt-8 pointer-events-auto"
        >
          <button className="px-8 py-3 bg-gradient-to-r from-cyan-500 to-blue-500 hover:from-cyan-400 hover:to-blue-400 text-slate-950 rounded-lg font-bold transition-all transform hover:scale-105 shadow-lg shadow-cyan-500/50">
            Get Started
          </button>
          <button className="px-8 py-3 bg-slate-800/50 hover:bg-slate-700/50 text-white rounded-lg font-semibold transition-all border border-slate-600 backdrop-blur-sm hover:border-slate-500">
            Learn More
          </button>
        </motion.div>
      </div>
    </div>
  );
}
