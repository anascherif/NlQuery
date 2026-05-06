import { SVGProps } from 'react';

export function ArcGaugeIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 200 200" {...props}>
      {/* Background arc */}
      <circle cx="100" cy="100" r="90" fill="none" stroke="rgba(255,255,255,0.1)" strokeWidth="8" />
      
      {/* Gradient arc - animated */}
      <defs>
        <linearGradient id="arcGradient" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#00d9ff" />
          <stop offset="50%" stopColor="#7c3aed" />
          <stop offset="100%" stopColor="#00d9ff" />
        </linearGradient>
      </defs>
      
      {/* Progress arc (87% = 313.2 degrees) */}
      <circle
        cx="100"
        cy="100"
        r="90"
        fill="none"
        stroke="url(#arcGradient)"
        strokeWidth="8"
        strokeDasharray="489.84 562.62"
        strokeLinecap="round"
        transform="rotate(-90 100 100)"
        opacity="0.8"
      />
      
      {/* Inner glow circle */}
      <circle cx="100" cy="100" r="70" fill="rgba(0, 217, 255, 0.05)" />
    </svg>
  );
}
