// The sounds before an announcement, made here: no one else's recording is used. The user chose them by ear.
// They only call for attention: "alarm" is not a building's fire alarm.

import { RATE } from './sound.js';

// notes: [Hz, when it starts, how long it rings], in seconds.
function bell(notes, loudest) {
  const sound = new Float32Array(Math.round(RATE * Math.max(...notes.map(([, at, long]) => at + long))));
  for (const [hz, at, long] of notes) {
    const start = Math.round(at * RATE);
    const turn = 2 * Math.PI * hz;
    for (let i = 0; i < RATE * long && start + i < sound.length; i++) {
      const t = i / RATE;
      const edge = Math.min(1, t / 0.006) * Math.min(1, (long - t) / 0.05);
      sound[start + i] += edge * Math.exp((-3.2 * t) / long)
        * (Math.sin(turn * t) + 0.35 * Math.exp(-4 * t) * Math.sin(2 * turn * t) + 0.12 * Math.exp(-8 * t) * Math.sin(3 * turn * t));
    }
  }
  const peak = sound.reduce((most, value) => Math.max(most, Math.abs(value)), 0);
  return sound.map((value) => (value * loudest) / peak);
}

function twoPitches(first, second, each, times, level) {
  const sound = new Float32Array(Math.round(RATE * each * times));
  let phase = 0;
  for (let i = 0; i < sound.length; i++) {
    const turn = Math.floor(i / (RATE * each));
    const t = i / RATE - turn * each;
    phase += (2 * Math.PI * (turn % 2 ? second : first)) / RATE;
    sound[i] = (level * Math.max(0, Math.min(1, t / 0.008, (each - t) / 0.008)) * (Math.sin(phase) + 0.3 * Math.sin(3 * phase))) / 1.3;
  }
  return sound;
}

// By the service's own names (Chime in catalog.py).
const CHIMES = {
  none: () => new Float32Array(0),
  soft: () => bell([[587.33, 0, 1.4]], 0.18),
  'two-tone': () => bell([[659.26, 0, 1], [523.25, 0.55, 1.4]], 0.3),
  alarm: () => twoPitches(800, 1000, 0.35, 6, 0.3),
};

export const chime = (name) => CHIMES[name]();
