// Mixing and encoding the page's spoken announcement.

export const RATE = 48000;
const FRAME = RATE / 100;

function loudness(samples) {
  const levels = new Float32Array(Math.floor(samples.length / FRAME));
  for (let frame = 0; frame < levels.length; frame++) {
    let sum = 0;
    for (let i = frame * FRAME; i < (frame + 1) * FRAME; i++) sum += samples[i] ** 2;
    levels[frame] = Math.sqrt(sum / FRAME);
  }
  const loudest = levels.reduce((a, b) => Math.max(a, b), 0);
  const sorted = [...levels].sort((a, b) => a - b);
  const noise = sorted[Math.floor(sorted.length * 0.03)] ?? 0;
  const threshold = Math.max(loudest * 0.02, Math.min(noise * 3, loudest * 0.3), 0.0015);
  const spoken = Array.from(levels).filter((value) => value > threshold);
  return Math.sqrt(spoken.reduce((sum, value) => sum + value ** 2, 0) / Math.max(spoken.length, 1));
}

// The chime, then the readings one after another (Thai, then English), all of that `repeat` times but the chime.
// null: longer than ten minutes, which would fill the browser's memory.
export function announcement(chime, readings, repeat, volume) {
  const gaps = { chime: 0.4 * RATE, language: 0.8 * RATE, repeat: 1.2 * RATE };
  const once = readings.reduce((sum, reading) => sum + reading.length, 0) + gaps.language * (readings.length - 1);
  const start = chime.length ? chime.length + gaps.chime : 0;
  const length = start + once * repeat + gaps.repeat * (repeat - 1);
  if (length > 600 * RATE) return null;
  const levels = readings.map(loudness);
  const quietest = Math.min(...levels);
  const whole = new Float32Array(length);
  for (let i = 0; i < chime.length; i++) whole[i] = chime[i] * volume;
  let at = start;
  for (let turn = 0; turn < repeat; turn++) {
    readings.forEach((reading, n) => {
      const gain = levels[n] > 0 ? quietest / levels[n] : 1;
      for (let i = 0; i < reading.length; i++) whole[at + i] = reading[i] * gain;
      at += reading.length + (n < readings.length - 1 ? gaps.language : gaps.repeat);
    });
  }
  return whole;
}

export async function decoded(blob) {
  const decoder = new OfflineAudioContext(1, 1, RATE);
  return (await decoder.decodeAudioData(await blob.arrayBuffer())).getChannelData(0);
}

// A WAV file of 16 bits.
export function wav(samples) {
  const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const text = (at, letters) => [...letters].forEach((letter, i) => view.setUint8(at + i, letter.charCodeAt(0)));
  text(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  text(8, 'WAVEfmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, RATE, true);
  view.setUint32(28, RATE * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  text(36, 'data');
  view.setUint32(40, samples.length * 2, true);
  samples.forEach((value, i) => view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, value)) * 32767, true));
  return new Blob([view], { type: 'audio/wav' });
}
