/**
 * Real browser voice controller:
 * - Captures microphone audio via Web Audio API and encodes true 16-bit PCM WAV (no ffmpeg needed).
 * - Computes live RMS energy for real-time Voice Activity Detection (VAD) visualization.
 * - Supports Web Speech API SpeechRecognition fallback when faster-whisper isn't installed.
 * - Provides interruptible SpeechSynthesis TTS playback (barge-in cancels immediately).
 */

import { api } from "./api";

export type VoiceState = "idle" | "listening" | "processing" | "speaking";

export function speechRecognitionAvailable(): boolean {
  const w = window as unknown as Record<string, unknown>;
  return Boolean(w.SpeechRecognition || w.webkitSpeechRecognition);
}

let activeAudioEl: HTMLAudioElement | null = null;

export function stopSpeaking(): void {
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }
  if (activeAudioEl) {
    activeAudioEl.pause();
    activeAudioEl.currentTime = 0;
    activeAudioEl = null;
  }
}

export async function speakText(text: string, onEnd?: () => void): Promise<string> {
  stopSpeaking();
  const clean = text.replace(/[#*`]/g, "").slice(0, 1200);
  if (!clean.trim()) {
    onEnd?.();
    return "none";
  }

  try {
    const res = await api.synthesize(clean);
    if (res.audioUrl && !res.fallback) {
      const audio = new Audio(res.audioUrl);
      activeAudioEl = audio;
      audio.onended = () => {
        activeAudioEl = null;
        onEnd?.();
      };
      await audio.play();
      return res.engine;
    }
  } catch {
    // Fallback cleanly to browser SpeechSynthesis
  }

  if ("speechSynthesis" in window) {
    const utt = new SpeechSynthesisUtterance(clean);
    utt.rate = 1.02;
    utt.pitch = 0.96;
    utt.onend = () => onEnd?.();
    utt.onerror = () => onEnd?.();
    window.speechSynthesis.speak(utt);
    return "browser_speech_synthesis";
  }
  onEnd?.();
  return "unavailable";
}

function encodeWav(chunks: Float32Array[], sampleRate: number): Blob {
  const totalLen = chunks.reduce((acc, c) => acc + c.length, 0);
  const buffer = new ArrayBuffer(44 + totalLen * 2);
  const view = new DataView(buffer);

  const writeStr = (offset: number, s: string) => {
    for (let i = 0; i < s.length; i++) view.setUint8(offset + i, s.charCodeAt(i));
  };
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + totalLen * 2, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, totalLen * 2, true);

  let offset = 44;
  for (const chunk of chunks) {
    for (let i = 0; i < chunk.length; i++) {
      const s = Math.max(-1, Math.min(1, chunk[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
      offset += 2;
    }
  }
  return new Blob([buffer], { type: "audio/wav" });
}

export interface MicSession {
  stop: () => Promise<{ blob: Blob; transcript: string; engine: string; vadSummary: string }>;
}

export async function startMicSession(opts: {
  preferBrowserStt: boolean;
  onLevel: (rms: number) => void;
  onInterimTranscript?: (text: string) => void;
}): Promise<MicSession> {
  // Barge-in: interrupt any active TTS as soon as user starts speaking
  stopSpeaking();

  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const audioCtx = new AudioContext();
  const source = audioCtx.createMediaStreamSource(stream);
  const processor = audioCtx.createScriptProcessor(4096, 1, 1);
  const chunks: Float32Array[] = [];

  processor.onaudioprocess = (e) => {
    const input = e.inputBuffer.getChannelData(0);
    chunks.push(new Float32Array(input));
    let sum = 0;
    for (let i = 0; i < input.length; i++) sum += input[i] * input[i];
    const rms = Math.min(1, Math.sqrt(sum / input.length) * 4.5);
    opts.onLevel(rms);
  };
  source.connect(processor);
  processor.connect(audioCtx.destination);

  let browserTranscript = "";
  let recognition: { stop: () => void } | null = null;
  if (opts.preferBrowserStt && speechRecognitionAvailable()) {
    const w = window as unknown as Record<string, new () => Record<string, unknown>>;
    const Rec = w.SpeechRecognition || w.webkitSpeechRecognition;
    const rec = new Rec() as Record<string, unknown>;
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = "en-US";
    rec.onresult = (event: { results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => {
      let full = "";
      for (let i = 0; i < event.results.length; i++) full += event.results[i][0].transcript;
      browserTranscript = full.trim();
      opts.onInterimTranscript?.(browserTranscript);
    };
    try {
      (rec.start as () => void)();
      recognition = rec as unknown as { stop: () => void };
    } catch {
      recognition = null;
    }
  }

  return {
    stop: async () => {
      try {
        recognition?.stop();
      } catch {
        // ignore
      }
      processor.disconnect();
      source.disconnect();
      stream.getTracks().forEach((t) => t.stop());
      const sr = audioCtx.sampleRate;
      await audioCtx.close();
      opts.onLevel(0);

      const wavBlob = encodeWav(chunks, sr);
      let transcript = browserTranscript;
      let engine = browserTranscript ? "browser_speech_api" : "none";
      let vadSummary = "";

      try {
        const res = await api.transcribeWav(wavBlob);
        if (res.vad) {
          vadSummary = `${res.vad.duration_s ?? 0}s audio · VAD speech=${res.vad.has_speech ? "detected" : "silent"}`;
        }
        if (res.transcribed && res.text.trim()) {
          transcript = res.text.trim();
          engine = res.engine;
        }
      } catch {
        // Keep browserTranscript if available
      }
      return { blob: wavBlob, transcript, engine, vadSummary };
    },
  };
}
