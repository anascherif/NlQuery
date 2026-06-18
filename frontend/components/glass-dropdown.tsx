'use client';

import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { ChevronDown } from 'lucide-react';

interface GlassDropdownOption {
  value: string;
  label: string;
  badge?: string;
}

interface GlassDropdownProps {
  value: string;
  options: GlassDropdownOption[];
  onChange: (value: string) => void;
  icon?: React.ReactNode;
  label?: string;
}

export function GlassDropdown({ value, options, onChange, icon, label }: GlassDropdownProps) {
  const [open, setOpen] = useState(false);
  const [openUp, setOpenUp] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);

  const selected = options.find((o) => o.value === value);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleToggle = () => {
    if (!open && containerRef.current) {
      const rect = containerRef.current.getBoundingClientRect();
      const spaceBelow = window.innerHeight - rect.bottom;
      setOpenUp(spaceBelow < 250);
    }
    setOpen(!open);
  };

  const handleSelect = (optValue: string) => {
    onChange(optValue);
    setOpen(false);
  };

  return (
    <div ref={containerRef} className="relative">
      {label && (
        <span className="block text-[11px] text-muted-foreground/60 mb-1.5 ml-1 font-medium uppercase tracking-wider">{label}</span>
      )}
      <button
        type="button"
        onClick={handleToggle}
        className="flex items-center gap-2 px-4 py-2.5 bg-white/[0.04] border border-white/[0.08] hover:border-cyan-500/30 rounded-xl text-sm text-foreground cursor-pointer transition-all duration-300 min-w-[180px] group"
      >
        {icon && (
          <span className="text-cyan-400/70 group-hover:text-cyan-400 transition-colors shrink-0">
            {icon}
          </span>
        )}
        <span className="flex-1 text-left truncate">{selected?.label || value}</span>
        <motion.span
          animate={{ rotate: open ? 180 : 0 }}
          transition={{ duration: 0.2 }}
          className="text-muted-foreground shrink-0"
        >
          <ChevronDown size={16} />
        </motion.span>
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            ref={panelRef}
            initial={{ opacity: 0, y: openUp ? 8 : -8, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: openUp ? 8 : -8, scale: 0.96 }}
            transition={{ duration: 0.15, ease: [0.22, 1, 0.36, 1] }}
            className={`absolute ${openUp ? 'bottom-full mb-2' : 'top-full mt-2'} left-0 min-w-[220px] bg-[#1a1a1a]/95 backdrop-blur-xl border border-white/[0.08] rounded-xl shadow-lg shadow-cyan-500/5 z-[100] overflow-hidden`}
            style={{ maxHeight: 'min(360px, 50vh)', overflowY: 'auto' }}
          >
            <div className="py-1">
              {options.map((opt) => {
                const isSelected = opt.value === value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => handleSelect(opt.value)}
                    className={`w-full flex items-center gap-3 px-4 py-2.5 text-sm text-left transition-all duration-200
                      ${isSelected ? 'text-cyan-400 bg-cyan-500/5 border-l-2 border-l-cyan-400' : 'text-muted-foreground hover:text-foreground hover:bg-white/[0.03] border-l-2 border-l-transparent'}
                    `}
                  >
                    <span className={`w-1.5 h-1.5 rounded-full shrink-0 transition-all duration-300 ${isSelected ? 'bg-cyan-400 shadow-[0_0_6px_rgba(0,217,255,0.6)]' : 'bg-white/10'}`} />
                    <span className="flex-1">{opt.label}</span>
                    {opt.badge && (
                      <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-cyan-500/10 text-cyan-400/80 font-medium">{opt.badge}</span>
                    )}
                  </button>
                );
              })}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
