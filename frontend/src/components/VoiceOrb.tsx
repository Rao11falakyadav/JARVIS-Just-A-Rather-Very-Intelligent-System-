import { Mic, Square, Volume2 } from "lucide-react";
import type { VoiceState } from "../lib/voice";

export function VoiceOrb({
  state,
  level,
  onToggleListen,
  onStopSpeak,
  compact = false,
}: {
  state: VoiceState;
  level: number;
  onToggleListen: () => void;
  onStopSpeak: () => void;
  compact?: boolean;
}) {
  const isListening = state === "listening";
  const isProcessing = state === "processing";
  const isSpeaking = state === "speaking";
  const scale = isListening ? 1 + Math.min(0.22, level * 0.28) : 1;

  const size = compact ? "w-24 h-24" : "w-40 h-40";
  const bars = [0.42, 0.72, 1, 0.82, 0.56, 0.9, 0.48];
  const tickAngles = Array.from({ length: 12 }, (_, i) => i * 30);

  return (
    <div className="flex flex-col items-center gap-3.5">
      <div className={`relative flex items-center justify-center ${size}`}>
        {/* Expanding plasma ripple waves while active */}
        {(isListening || isSpeaking) && (
          <>
            <span className="absolute inset-4 rounded-full border border-cyan-400/50 orb-ripple" />
            <span className="absolute inset-4 rounded-full border border-blue-400/35 orb-ripple-delayed" />
          </>
        )}

        {/* Outer rotating calibrated telemetry ring (primary + brushed gold ticks) */}
        <svg
          viewBox="0 0 140 140"
          className={`absolute inset-0 w-full h-full pointer-events-none ${
            isProcessing ? "orb-spin-fast" : "orb-spin-slow"
          }`}
        >
          <circle
            cx="70"
            cy="70"
            r="65"
            fill="none"
            stroke="rgb(var(--pri-400))"
            strokeOpacity="0.22"
            strokeWidth="1"
            strokeDasharray="3 6"
          />
          <circle
            cx="70"
            cy="70"
            r="65"
            fill="none"
            stroke="rgb(var(--pri-400))"
            strokeOpacity={state === "idle" ? 0.65 : 0.95}
            strokeWidth="2"
            strokeLinecap="round"
            strokeDasharray="52 152 38 166"
          />
          {/* Radial degree ticks (gold) */}
          {tickAngles.map((deg) => (
            <line
              key={deg}
              x1="70"
              y1="9"
              x2="70"
              y2={deg % 90 === 0 ? "16" : "13"}
              stroke="rgb(var(--sec-400))"
              strokeOpacity={deg % 90 === 0 ? "0.75" : "0.38"}
              strokeWidth={deg % 90 === 0 ? "1.6" : "1"}
              transform={`rotate(${deg} 70 70)`}
            />
          ))}
        </svg>

        {/* Counter-rotating tactical ring */}
        <svg
          viewBox="0 0 140 140"
          className="absolute inset-3 w-[calc(100%-24px)] h-[calc(100%-24px)] pointer-events-none orb-spin-rev"
        >
          <polygon
            points="70,12 120,41 120,99 70,128 20,99 20,41"
            fill="none"
            stroke="rgb(var(--sec-400))"
            strokeOpacity={state === "idle" ? 0.35 : 0.65}
            strokeWidth="1.2"
          />
          <circle
            cx="70"
            cy="70"
            r="50"
            fill="none"
            stroke="rgb(var(--pri-400))"
            strokeOpacity="0.4"
            strokeWidth="1"
            strokeDasharray="16 24 8 28"
          />
        </svg>

        {/* Soft breathing radial energy backing */}
        <div
          className={`absolute inset-6 rounded-full transition-transform duration-150 ${
            state === "idle" ? "orb-breathe" : ""
          }`}
          style={{
            transform: `scale(${scale})`,
            background:
              "radial-gradient(circle, rgb(var(--pri-400) / 0.22) 0%, rgb(var(--sec-400) / 0.08) 45%, transparent 74%)",
          }}
        />

        {/* JARVIS voice core */}
        <button
          type="button"
          onClick={isSpeaking ? onStopSpeak : onToggleListen}
          title={
            isListening
              ? "Stop listening & transcribe"
              : isSpeaking
                ? "Interrupt speech output"
                : "Start voice command"
          }
          className={`relative z-10 flex items-center justify-center rounded-full bg-navy-900/95 border border-cyan-400/50 hover:border-cyan-200/80 hover:scale-105 active:scale-95 transition-all duration-200 shadow-[0_0_28px_var(--glow-primary),inset_0_0_18px_rgb(var(--pri-400)/0.18)] ${
            compact ? "w-12 h-12" : "w-20 h-20"
          }`}
        >
          {/* Subtle inner triangle reactor motif */}
          <svg
            viewBox="0 0 60 60"
            className="absolute inset-0 w-full h-full pointer-events-none opacity-45"
          >
            <polygon
              points="30,10 49,43 11,43"
              fill="none"
              stroke="rgb(var(--pri-300))"
              strokeWidth="1"
            />
          </svg>
          {isListening ? (
            <Square className={compact ? "w-4 h-4 text-cyan-300 fill-cyan-300" : "w-6 h-6 text-cyan-300 fill-cyan-300"} />
          ) : isSpeaking ? (
            <Volume2 className={compact ? "w-5 h-5 text-blue-300" : "w-7 h-7 text-blue-300"} />
          ) : (
            <Mic className={compact ? "w-5 h-5 text-cyan-300" : "w-7 h-7 text-cyan-300"} />
          )}
        </button>
      </div>

      <div className="text-center space-y-2">
        <p className="text-[11px] font-mono uppercase tracking-[0.22em] text-slate-200">
          {state === "idle"
            ? "Core Standby"
            : isListening
              ? "Listening · Click to Finish"
              : isProcessing
                ? "Analyzing Directive"
                : "Transmitting · Click to Interrupt"}
        </p>

        {/* Live RMS-driven waveform equalizer when listening */}
        {isListening && (
          <div className="flex items-end justify-center gap-1 h-5">
            {bars.map((weight, i) => {
              const heightPct = Math.max(18, Math.min(100, Math.round(level * 125 * weight)));
              return (
                <span
                  key={i}
                  className="w-1 rounded-full bg-gradient-to-t from-blue-400 to-cyan-300 transition-all duration-75"
                  style={{ height: `${heightPct}%` }}
                />
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
