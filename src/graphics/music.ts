// Background music for the videos, synthesised here (drums, bass, chords, crowd), so there is no copyright or licence issue.
// Each post gets its own variation (tempo, key, chord order) from a seed; goals get a crowd roar.

const RATE = 44100;

function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function hashSeed(s: string) {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

const hz = (midi: number) => 440 * Math.pow(2, (midi - 69) / 12);

/** A stereo 16-bit WAV file of `seconds` length. `mood` "goal" adds a crowd roar at the start. */
export function musicWav(seconds: number, seed: number, mood: "goal" | "calm" | "normal" = "normal", style: "a" | "b" = "a"): Buffer {
  if (style === "b") return toWav(trapBed(seconds, seed), seconds);
  const r = rng(seed);
  const n = Math.ceil(seconds * RATE);
  const L = new Float32Array(n), R = new Float32Array(n);
  const bpm = mood === "calm" ? 100 + Math.floor(r() * 10) : 118 + Math.floor(r() * 12);
  const beat = 60 / bpm;
  const key = 45 + Math.floor(r() * 7); // A2 .. D#3
  // Minor-key progressions (scale steps from the root), one chord per bar.
  const progs = [[0, 8, 3, 10], [0, 5, 8, 7], [0, 10, 8, 7], [0, 3, 8, 10]];
  const prog = progs[Math.floor(r() * progs.length)];
  const noise = () => r() * 2 - 1;
  const add = (buf: Float32Array, i: number, v: number) => { if (i >= 0 && i < n) buf[i] += v; };
  const both = (i: number, v: number, pan = 0) => { add(L, i, v * (1 - pan)); add(R, i, v * (1 + pan)); };

  const kick = (t0: number, g = 1) => {
    const s0 = Math.floor(t0 * RATE);
    let ph = 0;
    for (let k = 0; k < 0.35 * RATE; k++) {
      const t = k / RATE;
      ph += (2 * Math.PI * (45 + 110 * Math.exp(-t * 30))) / RATE;
      both(s0 + k, Math.sin(ph) * Math.exp(-t * 9) * 0.9 * g);
    }
  };
  const clap = (t0: number) => {
    const s0 = Math.floor(t0 * RATE);
    let lp = 0;
    for (let k = 0; k < 0.25 * RATE; k++) {
      const t = k / RATE, x = noise();
      lp += 0.35 * (x - lp);
      const env = Math.exp(-t * 22) * (t < 0.03 ? 0.6 + 0.4 * Math.sin(t * 600) : 1);
      both(s0 + k, ((x - lp) * 0.5 + Math.sin(2 * Math.PI * 190 * t) * 0.25) * env * 0.5);
    }
  };
  const hat = (t0: number, g: number, pan: number) => {
    const s0 = Math.floor(t0 * RATE);
    let lp = 0;
    for (let k = 0; k < 0.06 * RATE; k++) {
      const x = noise();
      lp += 0.6 * (x - lp);
      both(s0 + k, (x - lp) * Math.exp(-(k / RATE) * 70) * g, pan);
    }
  };
  const crash = (t0: number, g = 0.35) => {
    const s0 = Math.floor(t0 * RATE);
    let lp = 0;
    for (let k = 0; k < 1.6 * RATE; k++) {
      const x = noise();
      lp += 0.5 * (x - lp);
      both(s0 + k, (x - lp) * Math.exp(-(k / RATE) * 2.2) * g, (r() - 0.5) * 0.3);
    }
  };
  const bassNote = (t0: number, dur: number, midi: number) => {
    const s0 = Math.floor(t0 * RATE), f = hz(midi);
    for (let k = 0; k < dur * RATE; k++) {
      const t = k / RATE, w = 2 * Math.PI * f * t;
      const v = Math.sin(w) + 0.45 * Math.sin(2 * w) + 0.2 * Math.sin(3 * w);
      const env = Math.min(1, t * 200) * Math.exp(-t * 3) * Math.min(1, (dur - t) * 60);
      both(s0 + k, v * env * 0.22);
    }
  };
  const pad = (t0: number, dur: number, root: number) => {
    const s0 = Math.floor(t0 * RATE);
    const notes = [root + 12, root + 15, root + 19, root + 24];
    for (let k = 0; k < dur * RATE; k++) {
      const t = k / RATE;
      const env = Math.min(1, t * 3) * Math.min(1, (dur - t) * 3);
      let v = 0;
      for (const m of notes) v += Math.sin(2 * Math.PI * hz(m) * t) + 0.5 * Math.sin(2 * Math.PI * hz(m) * 1.003 * t);
      both(s0 + k, v * env * 0.018, Math.sin(t * 0.7) * 0.3);
    }
  };

  // Arrangement: a hit at 0, then bars of 4 beats.
  crash(0, mood === "goal" ? 0.45 : 0.3);
  kick(0, 1.1);
  const bar = beat * 4;
  for (let b = 0; b * bar < seconds; b++) {
    const t0 = b * bar, root = key + prog[b % prog.length];
    pad(t0, bar, root);
    for (let q = 0; q < 4; q++) {
      const t = t0 + q * beat;
      if (mood !== "calm" || q % 2 === 0) kick(t);
      if (q % 2 === 1) clap(t);
      hat(t + beat / 2, 0.22, 0.25);
      if (mood !== "calm") hat(t, 0.1, -0.25);
      bassNote(t + (q % 2 ? beat / 2 : 0), beat * 0.45, root - 12 + (q === 3 && b % 2 ? 7 : 0));
    }
    if (b > 0 && b % 4 === 0) crash(t0, 0.22);
  }
  // Stadium crowd underneath (filtered noise with a slow swell); a roar for goals.
  let c1 = 0, c2 = 0;
  for (let i = 0; i < n; i++) {
    const t = i / RATE, x = noise();
    c1 += 0.08 * (x - c1);
    c2 += 0.08 * (c1 - c2);
    const swell = 0.6 + 0.4 * Math.sin(t * 0.9 + seed % 7);
    const roar = mood === "goal" ? 0.7 * Math.min(1, t * 2.5) * Math.exp(-Math.max(0, t - 1.2) * 0.7) : 0;
    const v = (c1 - c2 * 0.5) * (0.12 * swell + roar);
    add(L, i, v * (1 + 0.15 * Math.sin(t * 1.3)));
    add(R, i, v * (1 - 0.15 * Math.sin(t * 1.3)));
  }

  return toWav([L, R], seconds);
}

/** Master: soft-clip, normalise, fade in/out, 16-bit stereo WAV. */
function toWav([L, R]: Float32Array[], seconds: number): Buffer {
  const n = L.length;
  let peak = 0;
  for (let i = 0; i < n; i++) { L[i] = Math.tanh(L[i] * 1.2); R[i] = Math.tanh(R[i] * 1.2); peak = Math.max(peak, Math.abs(L[i]), Math.abs(R[i])); }
  const gain = 0.7 / (peak || 1);
  const out = Buffer.alloc(44 + n * 4);
  out.write("RIFF", 0); out.writeUInt32LE(36 + n * 4, 4); out.write("WAVE", 8);
  out.write("fmt ", 12); out.writeUInt32LE(16, 16); out.writeUInt16LE(1, 20); out.writeUInt16LE(2, 22);
  out.writeUInt32LE(RATE, 24); out.writeUInt32LE(RATE * 4, 28); out.writeUInt16LE(4, 32); out.writeUInt16LE(16, 34);
  out.write("data", 36); out.writeUInt32LE(n * 4, 40);
  for (let i = 0; i < n; i++) {
    const t = i / RATE, fade = Math.min(1, t * 50, (seconds - t) / 1.5);
    out.writeInt16LE(Math.round(Math.max(-1, Math.min(1, L[i] * gain * fade)) * 32767), 44 + i * 4);
    out.writeInt16LE(Math.round(Math.max(-1, Math.min(1, R[i] * gain * fade)) * 32767), 46 + i * 4);
  }
  return out;
}

/**
 * Second account (FOOTVORA): a different sound, so its videos never share music with the main account.
 * Half-time trap feel: 808 sub bass with glides, rolling hi-hats, snare on 3, plucked arpeggio, no crowd.
 */
function trapBed(seconds: number, seed: number): Float32Array[] {
  const r = rng(seed ^ 0x5bd1e995);
  const n = Math.ceil(seconds * RATE);
  const L = new Float32Array(n), R = new Float32Array(n);
  const bpm = 136 + Math.floor(r() * 12), beat = 60 / bpm, bar = beat * 4;
  const key = 37 + Math.floor(r() * 6); // C#2 .. F#2
  const progs = [[0, 0, 8, 7], [0, 3, 5, 3], [0, 8, 5, 10], [0, 0, 3, 7]];
  const prog = progs[Math.floor(r() * progs.length)];
  const noise = () => r() * 2 - 1;
  const add = (i: number, v: number, pan = 0) => { if (i >= 0 && i < n) { L[i] += v * (1 - pan); R[i] += v * (1 + pan); } };
  const kick = (t0: number) => {
    const s0 = Math.floor(t0 * RATE); let ph = 0;
    for (let k = 0; k < 0.25 * RATE; k++) { const t = k / RATE; ph += (2 * Math.PI * (50 + 140 * Math.exp(-t * 45))) / RATE; add(s0 + k, Math.sin(ph) * Math.exp(-t * 14) * 0.8); }
  };
  const snare = (t0: number) => {
    const s0 = Math.floor(t0 * RATE); let lp = 0;
    for (let k = 0; k < 0.3 * RATE; k++) { const t = k / RATE, x = noise(); lp += 0.25 * (x - lp); add(s0 + k, ((x - lp) * 0.7 * Math.exp(-t * 16) + Math.sin(2 * Math.PI * 220 * t) * 0.35 * Math.exp(-t * 30)) * 0.55); }
  };
  const hat = (t0: number, g: number) => {
    const s0 = Math.floor(t0 * RATE); let lp = 0;
    for (let k = 0; k < 0.035 * RATE; k++) { const x = noise(); lp += 0.7 * (x - lp); add(s0 + k, (x - lp) * Math.exp(-(k / RATE) * 110) * g, 0.2); }
  };
  const sub = (t0: number, dur: number, from: number, to: number) => {
    const s0 = Math.floor(t0 * RATE); let ph = 0;
    for (let k = 0; k < dur * RATE; k++) {
      const t = k / RATE, f = hz(to) + (hz(from) - hz(to)) * Math.exp(-t * 18);
      ph += (2 * Math.PI * f) / RATE;
      const env = Math.min(1, t * 300) * Math.exp(-t * 0.9) * Math.min(1, (dur - t) * 40);
      add(s0 + k, Math.tanh(Math.sin(ph) * 1.6) * env * 0.42);
    }
  };
  const pluck = (t0: number, midi: number, pan: number) => {
    const s0 = Math.floor(t0 * RATE), f = hz(midi);
    for (let k = 0; k < 0.4 * RATE; k++) {
      const t = k / RATE, w = 2 * Math.PI * f * t;
      add(s0 + k, (Math.sin(w) + 0.3 * Math.sin(3 * w) + 0.15 * Math.sin(5 * w)) * Math.exp(-t * 9) * 0.07, pan);
    }
  };
  for (let b = 0; b * bar < seconds; b++) {
    const t0 = b * bar, root = key + prog[b % prog.length], prev = key + prog[(b + prog.length - 1) % prog.length];
    kick(t0); kick(t0 + beat * 2.5); if (b % 2) kick(t0 + beat * 3.25);
    snare(t0 + beat * 2);
    for (let s16 = 0; s16 < 16; s16++) {
      const roll = b % 2 === 1 && s16 >= 12;
      hat(t0 + s16 * beat / 4, s16 % 4 === 0 ? 0.28 : 0.16);
      if (roll) hat(t0 + s16 * beat / 4 + beat / 8, 0.12);
    }
    sub(t0, beat * 2.4, prev, root); sub(t0 + beat * 2.5, beat * 1.4, root, root);
    const arp = [12, 19, 24, 27, 24, 19, 15, 19];
    for (let i = 0; i < 8; i++) pluck(t0 + i * beat / 2, root + 12 + arp[(i + b) % arp.length], i % 2 ? 0.35 : -0.35);
  }
  return [L, R];
}
