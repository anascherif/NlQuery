'use client';

import { motion } from 'framer-motion';
import { Database, ShieldCheck, Gauge, ChevronDown, Terminal } from 'lucide-react';
import { Typewriter } from './typewriter';

const STATS = [
  { icon: Gauge, label: 'Execution accuracy', value: '~85%' },
  { icon: ShieldCheck, label: 'Destructive queries blocked', value: '100%' },
  { icon: Database, label: 'Multi-provider LLMs', value: '3+' },
];

export function LandingHero() {
  return (
    <section className="relative flex flex-col items-center justify-center pt-10 pb-6 text-center sm:pt-16">
      {/* Status pill */}
      <motion.div
        initial={{ opacity: 0, y: -12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
        className="mb-6 inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-4 py-1.5 text-xs font-medium text-cyan-300"
      >
        <span className="relative flex h-2 w-2">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-cyan-400 opacity-75" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-cyan-400" />
        </span>
        <Terminal size={13} className="text-cyan-400" />
        system online — text-to-SQL with guardrails
      </motion.div>

      {/* Title */}
      <motion.h1
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, delay: 0.05 }}
        className="neon-title bg-gradient-to-r from-cyan-300 via-fuchsia-300 to-cyan-300 bg-[length:200%_auto] bg-clip-text text-6xl font-black tracking-tight text-transparent sm:text-8xl"
      >
        NLQuery
      </motion.h1>

      {/* Typewriter tagline */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, delay: 0.2 }}
        className="mt-5 min-h-[2.2rem] font-mono text-lg text-cyan-200/90 sm:text-2xl"
      >
        <span className="text-fuchsia-400">{'> '}</span>
        <Typewriter
          text={[
            'Ask your database in plain English.',
            'Get optimized, safe MySQL — instantly.',
            'AI confidence scoring on every query.',
            '7-layer guardrails. Zero destructive ops.',
          ]}
          speed={55}
          waitTime={1800}
          deleteSpeed={28}
          cursorChar="▋"
          cursorClassName="ml-0.5 text-cyan-400"
          className="font-mono"
        />
      </motion.div>

      {/* Stat chips */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, delay: 0.35 }}
        className="mt-8 flex flex-wrap items-center justify-center gap-3"
      >
        {STATS.map(({ icon: Icon, label, value }) => (
          <div
            key={label}
            className="group flex items-center gap-3 rounded-xl border border-white/10 bg-white/5 px-4 py-2.5 backdrop-blur-md transition-all hover:border-cyan-500/40 hover:bg-white/10"
          >
            <Icon size={18} className="text-cyan-400 transition-transform group-hover:scale-110" />
            <div className="text-left">
              <div className="text-base font-bold text-foreground">{value}</div>
              <div className="text-[10px] uppercase tracking-wider text-muted-foreground">{label}</div>
            </div>
          </div>
        ))}
      </motion.div>

      {/* Scroll cue */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.8, delay: 0.7 }}
        className="mt-10 flex flex-col items-center gap-1 text-muted-foreground"
      >
        <span className="text-[10px] uppercase tracking-[0.3em]">scroll</span>
        <motion.div
          animate={{ y: [0, 8, 0] }}
          transition={{ duration: 1.6, repeat: Infinity, ease: 'easeInOut' }}
        >
          <ChevronDown size={18} className="text-cyan-400" />
        </motion.div>
      </motion.div>
    </section>
  );
}
