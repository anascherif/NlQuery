export function BrandMark({ className }: { className?: string }) {
  return (
    <span className={`flex items-center gap-2.5 ${className ?? ''}`}>
      <svg viewBox="0 0 32 32" className="size-7 shrink-0" aria-hidden="true">
        <rect width="32" height="32" rx="8" fill="#141b2d" stroke="#27324b" />
        <path d="M8 10h11M8 16h16M8 22h8" stroke="#4cc9e8" strokeWidth="2.6" strokeLinecap="round" />
        <circle cx="22.5" cy="22" r="2.6" fill="#5bd69b" />
      </svg>
      <span className="text-[17px] font-semibold tracking-tight text-foreground">NLQuery</span>
    </span>
  );
}
