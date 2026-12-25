interface PulsePressureDialProps {
  momentum: number;
  label: string;
}

/**
 * Radial MatchPulse pressure gauge driven directly by real backend momentum (-100..+100).
 */
export function PulsePressureDial({ momentum, label }: PulsePressureDialProps) {
  const clamped = Math.max(-100, Math.min(100, momentum));
  // Map -100..+100 to needle angle -90deg..+90deg
  const angleDeg = (clamped / 100) * 86;
  const strokeColor = clamped >= 12 ? "#b4ff39" : clamped <= -12 ? "#fb7185" : "#22d3ee";

  return (
    <div
      className="flex flex-col items-center justify-center rounded-xl border border-lime-300/30 bg-[#071a29]/80 px-3 py-2.5 shadow-inner shadow-black/30"
      aria-label={`MatchPulse pressure gauge: ${momentum.toFixed(1)}, ${label}`}
    >
      <svg viewBox="0 0 120 68" className="h-12 w-24 overflow-visible" aria-hidden="true">
        <defs>
          <linearGradient id="pulseArcGrad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#fb7185" />
            <stop offset="50%" stopColor="#22d3ee" />
            <stop offset="100%" stopColor="#b4ff39" />
          </linearGradient>
        </defs>
        {/* Background track */}
        <path
          d="M 12 60 A 48 48 0 0 1 108 60"
          fill="none"
          stroke="rgba(148,163,184,0.22)"
          strokeWidth="8"
          strokeLinecap="round"
        />
        {/* Spectrum arc */}
        <path
          d="M 12 60 A 48 48 0 0 1 108 60"
          fill="none"
          stroke="url(#pulseArcGrad)"
          strokeWidth="5"
          strokeLinecap="round"
          opacity="0.9"
        />
        {/* Needle */}
        <g
          transform={`rotate(${angleDeg} 60 60)`}
          style={{ transition: "transform 420ms cubic-bezier(0.22, 1, 0.36, 1)" }}
        >
          <line x1="60" y1="60" x2="60" y2="20" stroke={strokeColor} strokeWidth="3" strokeLinecap="round" />
          <circle cx="60" cy="60" r="5" fill={strokeColor} stroke="#061322" strokeWidth="2" />
        </g>
      </svg>
      <div className="-mt-0.5 text-center leading-tight">
        <p className="font-mono text-sm font-extrabold tabular-nums" style={{ color: strokeColor }}>
          {clamped >= 0 ? "+" : ""}
          {clamped.toFixed(0)}
        </p>
        <p className="text-[9px] font-bold uppercase tracking-wider text-slate-300">{label}</p>
      </div>
    </div>
  );
}
