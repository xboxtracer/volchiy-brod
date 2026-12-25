#!/usr/bin/env node
// Оригинальный синтезатор звуков «Волчий брод — Северный тракт».
// Запуск из worktree: node godot/tools/gen_audio.mjs
// Пишет PCM WAV 16 бит / 44100 Гц в godot/assets/audio. Детерминирован:
// одинаковый код даёт одинаковые байты. Внешние сэмплы и библиотеки не используются.
// Это не измерение громкости: пик и RMS ниже — только контроль не-тишины.

import { mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import crypto from 'node:crypto';

const SR = 44100;
const OUT_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'assets', 'audio');
mkdirSync(OUT_DIR, { recursive: true });

// ---------------------------------------------------------------------------
// Детерминированный ГПСЧ и общие помощники
// ---------------------------------------------------------------------------

function mulberry32(seed) {
    let a = seed >>> 0;
    return function next() {
        a = (a + 0x6D2B79F5) | 0;
        let t = Math.imul(a ^ (a >>> 15), 1 | a);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

function normalize(channels, targetPeak) {
    let peak = 0;
    for (const ch of channels) {
        for (let i = 0; i < ch.length; i++) {
            const a = Math.abs(ch[i]);
            if (a > peak) peak = a;
        }
    }
    if (peak <= 1e-9) throw new Error('Тишина вместо сигнала');
    const k = targetPeak / peak;
    for (const ch of channels) {
        for (let i = 0; i < ch.length; i++) ch[i] *= k;
    }
    return channels;
}

function fadeEdges(channels, fadeInSeconds, fadeOutSeconds) {
    const n = channels[0].length;
    const fi = Math.min(n, Math.max(1, Math.round(fadeInSeconds * SR)));
    const fo = Math.min(n, Math.max(1, Math.round(fadeOutSeconds * SR)));
    for (const ch of channels) {
        for (let i = 0; i < fi; i++) ch[i] *= i / fi;
        for (let i = 0; i < fo; i++) ch[n - 1 - i] *= i / fo;
    }
}

// Бесшовная петля: длина L, последние F сэмплов — кроссфейд с началом.
// В результате out[L-1] и out[0] — соседние сэмплы исходного сигнала.
function crossfadeLoop(channels, loopLength, fadeLength) {
    return channels.map((ch) => {
        const out = new Float64Array(loopLength);
        for (let i = 0; i < loopLength; i++) out[i] = ch[i];
        for (let i = 0; i < fadeLength; i++) {
            const a = i / fadeLength;
            out[i] = ch[i] * a + ch[loopLength + i] * (1 - a);
        }
        return out;
    });
}

function writeWav(fileName, channels) {
    const channelCount = channels.length;
    const frames = channels[0].length;
    const dataBytes = frames * channelCount * 2;
    const buf = Buffer.alloc(44 + dataBytes);
    buf.write('RIFF', 0, 'ascii');
    buf.writeUInt32LE(36 + dataBytes, 4);
    buf.write('WAVE', 8, 'ascii');
    buf.write('fmt ', 12, 'ascii');
    buf.writeUInt32LE(16, 16);
    buf.writeUInt16LE(1, 20); // PCM
    buf.writeUInt16LE(channelCount, 22);
    buf.writeUInt32LE(SR, 24);
    buf.writeUInt32LE(SR * channelCount * 2, 28);
    buf.writeUInt16LE(channelCount * 2, 32);
    buf.writeUInt16LE(16, 34);
    buf.write('data', 36, 'ascii');
    buf.writeUInt32LE(dataBytes, 40);

    let offset = 44;
    let peak = 0;
    let sumSquares = 0;
    let nonZero = 0;
    for (let i = 0; i < frames; i++) {
        for (let c = 0; c < channelCount; c++) {
            let v = channels[c][i];
            if (v > 1) v = 1;
            if (v < -1) v = -1;
            const abs = Math.abs(v);
            if (abs > peak) peak = abs;
            sumSquares += v * v;
            if (abs > 1e-4) nonZero++;
            buf.writeInt16LE(Math.round(v * 32767), offset);
            offset += 2;
        }
    }
    const filePath = path.join(OUT_DIR, fileName);
    writeFileSync(filePath, buf);
    const rms = Math.sqrt(sumSquares / (frames * channelCount));
    const sha = crypto.createHash('sha256').update(buf).digest('hex').slice(0, 10);
    const row = [
        fileName.padEnd(20),
        `${(frames / SR).toFixed(2)}s`.padStart(7),
        `ch=${channelCount}`,
        `peak=${peak.toFixed(3)}`,
        `rms=${rms.toFixed(4)}`,
        `rms=${(20 * Math.log10(Math.max(rms, 1e-9))).toFixed(1)}dBFS`,
        `nz=${nonZero}`,
        `sha=${sha}`,
    ];
    console.log(row.join('  '));
    return { fileName, frames, channelCount, peak, rms, nonZero };
}

// ---------------------------------------------------------------------------
// Боевые и интерфейсные one-shot звуки
// ---------------------------------------------------------------------------

function makeSwing(seed, variant) {
    const rng = mulberry32(seed);
    const dur = 0.22 + 0.03 * variant;
    const n = Math.round(dur * SR);
    const out = new Float64Array(n);
    let lp = 0;
    let lp2 = 0;
    let phase = 0;
    const f0 = 520 - 50 * variant;
    for (let i = 0; i < n; i++) {
        const t = i / SR;
        const u = t / dur;
        const env = Math.pow(Math.sin(Math.PI * u), 1.4) * Math.pow(1 - u, 0.25);
        const cutoff = 900 + 1500 * Math.sin(Math.PI * u);
        const a = 1 - Math.exp(-2 * Math.PI * cutoff / SR);
        lp += a * ((rng() * 2 - 1) - lp);
        lp2 += a * 0.35 * (lp - lp2);
        const f = f0 * Math.exp(-2.6 * u) + 70;
        phase += 2 * Math.PI * f / SR;
        out[i] = env * (0.75 * (lp - lp2) + 0.30 * Math.sin(phase));
    }
    fadeEdges([out], 0.004, 0.02);
    return normalize([out], 0.55);
}

function makeHit(seed, variant) {
    const rng = mulberry32(seed);
    const dur = 0.19 + 0.025 * variant;
    const n = Math.round(dur * SR);
    const out = new Float64Array(n);
    let lp = 0;
    let phase = 0;
    let pingPhase = 0;
    const fStart = 150 + 10 * variant;
    for (let i = 0; i < n; i++) {
        const t = i / SR;
        const f = 46 + fStart * Math.exp(-t / 0.045);
        phase += 2 * Math.PI * f / SR;
        const thump = Math.sin(phase) * Math.exp(-t / 0.075);
        lp += (1 - Math.exp(-2 * Math.PI * 1800 / SR)) * ((rng() * 2 - 1) - lp);
        const crack = lp * Math.exp(-t / 0.028);
        pingPhase += 2 * Math.PI * (610 + 45 * variant) / SR;
        const ping = Math.sin(pingPhase) * Math.exp(-t / 0.035) * 0.2;
        out[i] = 0.95 * thump + 0.55 * crack + ping;
    }
    fadeEdges([out], 0.001, 0.025);
    return normalize([out], 0.86);
}

function makeGrowl(seed, variant) {
    const rng = mulberry32(seed);
    const dur = 0.78 + 0.14 * variant;
    const n = Math.round(dur * SR);
    const out = new Float64Array(n);
    let phase = 0;
    let lp = 0;
    const f0 = 58 + variant * 7;
    for (let i = 0; i < n; i++) {
        const t = i / SR;
        const u = t / dur;
        const f = f0 * (1 + 0.05 * Math.sin(2 * Math.PI * 5.1 * t)) * (1 - 0.1 * u);
        phase += 2 * Math.PI * f / SR;
        const rough = 0.62 + 0.38 * Math.sin(2 * Math.PI * (24 + variant * 2.5) * t);
        const saw = Math.sin(phase) + 0.55 * Math.sin(2 * phase + 0.4) + 0.3 * Math.sin(3 * phase) + 0.15 * Math.sin(4 * phase);
        lp += (1 - Math.exp(-2 * Math.PI * 420 / SR)) * ((rng() * 2 - 1) - lp);
        const env = Math.pow(Math.sin(Math.PI * Math.min(1, u * 1.05)), 0.7) * (0.45 + 0.55 * Math.sin(Math.PI * u));
        out[i] = env * (0.5 * rough * saw + 0.7 * lp);
    }
    fadeEdges([out], 0.05, 0.08);
    return normalize([out], 0.64);
}

function makeWolfHurt(seed, variant) {
    const rng = mulberry32(seed);
    const dur = 0.42 + 0.06 * variant;
    const n = Math.round(dur * SR);
    const out = new Float64Array(n);
    let phase = 0;
    let lp = 0;
    for (let i = 0; i < n; i++) {
        const t = i / SR;
        const u = t / dur;
        const f = (430 - 90 * variant) * (1 - 0.48 * u) * (1 + 0.04 * Math.sin(2 * Math.PI * 32 * t));
        phase += 2 * Math.PI * f / SR;
        const env = (1 - Math.exp(-t / 0.012)) * Math.exp(-t / 0.12) * Math.pow(1 - u, 0.5);
        lp += (1 - Math.exp(-2 * Math.PI * 1500 / SR)) * ((rng() * 2 - 1) - lp);
        out[i] = env * (Math.sin(phase) + 0.4 * Math.sin(2 * phase) + 0.7 * lp);
    }
    fadeEdges([out], 0.003, 0.03);
    return normalize([out], 0.56);
}

function makeWolfDeath(seed) {
    const rng = mulberry32(seed);
    const dur = 1.3;
    const n = Math.round(dur * SR);
    const out = new Float64Array(n);
    let phase = 0;
    let lp = 0;
    for (let i = 0; i < n; i++) {
        const t = i / SR;
        const u = t / dur;
        const f = 310 * Math.pow(0.42, u) * (1 + 0.018 * Math.sin(2 * Math.PI * 5.4 * t));
        phase += 2 * Math.PI * f / SR;
        const attack = 1 - Math.exp(-t / 0.12);
        const release = Math.pow(1 - u, 0.6);
        let env = attack * release;
        if (u > 0.64) env *= Math.max(0.0, 1 - (u - 0.64) / 0.36) * 0.65 + 0.35;
        lp += (1 - Math.exp(-2 * Math.PI * 380 / SR)) * ((rng() * 2 - 1) - lp);
        out[i] = env * (Math.sin(phase) + 0.26 * Math.sin(2 * phase + 0.2) + 0.1 * Math.sin(3 * phase) + 0.12 * lp);
    }
    fadeEdges([out], 0.02, 0.05);
    return normalize([out], 0.55);
}

function makePlayerHurt(seed, variant) {
    const rng = mulberry32(seed);
    const dur = 0.25 + 0.05 * variant;
    const n = Math.round(dur * SR);
    const out = new Float64Array(n);
    let phase = 0;
    let lp = 0;
    for (let i = 0; i < n; i++) {
        const t = i / SR;
        const u = t / dur;
        const f = (165 - 12 * variant) * (1 - 0.32 * u) * (1 + 0.025 * Math.sin(2 * Math.PI * 22 * t));
        phase += 2 * Math.PI * f / SR;
        const env = (1 - Math.exp(-t / 0.012)) * Math.exp(-t / 0.085) * Math.pow(1 - u, 0.45);
        lp += (1 - Math.exp(-2 * Math.PI * 900 / SR)) * ((rng() * 2 - 1) - lp);
        out[i] = env * (Math.sin(phase) + 0.45 * Math.sin(2 * phase) + 0.25 * Math.sin(3 * phase) + 0.5 * lp);
    }
    fadeEdges([out], 0.003, 0.03);
    return normalize([out], 0.58);
}

function makeVictory(seed) {
    const rng = mulberry32(seed);
    const dur = 1.9;
    const n = Math.round(dur * SR);
    const out = new Float64Array(n);
    const notes = [
        [293.66, 0.00], [349.23, 0.13], [392.00, 0.26], [440.00, 0.39],
        [587.33, 0.62], [293.66, 0.82], [440.00, 0.82], [587.33, 0.82], [739.99, 1.02],
    ];
    for (const [f, start] of notes) {
        const startIndex = Math.round(start * SR);
        const detune = 1 + (rng() - 0.5) * 0.004;
        for (let i = startIndex; i < n; i++) {
            const t = (i - startIndex) / SR;
            const env = (1 - Math.exp(-t / 0.008)) * Math.exp(-t / 0.55);
            const w = 2 * Math.PI * f * detune * t;
            out[i] += env * (Math.sin(w) + 0.35 * Math.sin(2.01 * w) + 0.14 * Math.sin(3.02 * w)) * 0.3;
        }
    }
    fadeEdges([out], 0.002, 0.08);
    return normalize([out], 0.58);
}

function makeDefeat(seed) {
    const rng = mulberry32(seed);
    const dur = 1.55;
    const n = Math.round(dur * SR);
    const out = new Float64Array(n);
    const notes = [[130.81, 0.0], [110.0, 0.28], [87.31, 0.58]];
    for (const [f, start] of notes) {
        const startIndex = Math.round(start * SR);
        for (let i = startIndex; i < n; i++) {
            const t = (i - startIndex) / SR;
            const env = (1 - Math.exp(-t / 0.02)) * Math.exp(-t / 0.75);
            const w = 2 * Math.PI * f * t;
            out[i] += env * (Math.sin(w) + 0.3 * Math.sin(2 * w) + 0.12 * Math.sin(3 * w)) * 0.35;
        }
    }
    let lp = 0;
    for (let i = 0; i < n; i++) {
        lp += (1 - Math.exp(-2 * Math.PI * 300 / SR)) * ((rng() * 2 - 1) - lp);
        out[i] += lp * 0.04 * Math.max(0, 1 - i / n * 0.6);
    }
    fadeEdges([out], 0.005, 0.1);
    return normalize([out], 0.52);
}

function makeUiClick(seed) {
    const dur = 0.06;
    const n = Math.round(dur * SR);
    const out = new Float64Array(n);
    for (let i = 0; i < n; i++) {
        const t = i / SR;
        out[i] = Math.exp(-t / 0.012) * (Math.sin(2 * Math.PI * 1250 * t) + 0.4 * Math.sin(2 * Math.PI * 700 * t));
    }
    fadeEdges([out], 0.001, 0.01);
    return normalize([out], 0.34);
}

function makeUiConfirm(seed) {
    const dur = 0.42;
    const n = Math.round(dur * SR);
    const out = new Float64Array(n);
    const notes = [[660.0, 0.0], [990.0, 0.11]];
    for (const [f, start] of notes) {
        const startIndex = Math.round(start * SR);
        for (let i = startIndex; i < n; i++) {
            const t = (i - startIndex) / SR;
            const env = (1 - Math.exp(-t / 0.006)) * Math.exp(-t / 0.12);
            const w = 2 * Math.PI * f * t;
            out[i] += env * (Math.sin(w) + 0.3 * Math.sin(2 * w)) * 0.35;
        }
    }
    fadeEdges([out], 0.002, 0.04);
    return normalize([out], 0.4);
}

function makeUiDeny(seed) {
    const dur = 0.24;
    const n = Math.round(dur * SR);
    const out = new Float64Array(n);
    for (let i = 0; i < n; i++) {
        const t = i / SR;
        const pulse = t < 0.11 ? Math.exp(-t / 0.055) : (t > 0.14 ? Math.exp(-(t - 0.14) / 0.055) : 0.0);
        const f = t < 0.13 ? 176.0 : 148.0;
        const w = 2 * Math.PI * f * t;
        out[i] = pulse * (Math.sin(w) + 0.4 * Math.sin(2 * w) + 0.2 * Math.sin(3 * w));
    }
    fadeEdges([out], 0.002, 0.02);
    return normalize([out], 0.4);
}

// ---------------------------------------------------------------------------
// Петли: музыка и ветер
// ---------------------------------------------------------------------------

function makeMusic(seed, loopSeconds = 16, fadeSeconds = 1.5) {
    const rng = mulberry32(seed);
    const L = Math.round(loopSeconds * SR);
    const F = Math.round(fadeSeconds * SR);
    const n = L + F;
    const left = new Float64Array(n);
    const right = new Float64Array(n);
    const notes = [73.416, 110.0, 146.83, 174.61, 220.0, 293.66, 329.63];
    const weights = [0.42, 0.32, 0.22, 0.16, 0.14, 0.08, 0.06];
    const lfoCycles = [1, 2, 1, 3, 2, 1, 2];
    const lfoPhases = notes.map(() => rng() * Math.PI * 2);
    const phaseLeft = notes.map(() => rng() * Math.PI * 2);
    const phaseRight = notes.map(() => rng() * Math.PI * 2);
    let lpLeft = 0;
    let lpRight = 0;
    const airCoef = 1 - Math.exp(-2 * Math.PI * 600 / SR);
    for (let i = 0; i < n; i++) {
        const t = i / SR;
        let sumLeft = 0;
        let sumRight = 0;
        for (let k = 0; k < notes.length; k++) {
            const amp = weights[k] * (0.55 + 0.45 * Math.sin(2 * Math.PI * (lfoCycles[k] / loopSeconds) * t + lfoPhases[k]));
            const f = notes[k];
            const wl = 2 * Math.PI * (f * 0.999) * t + phaseLeft[k];
            const wr = 2 * Math.PI * (f * 1.001) * t + phaseRight[k];
            sumLeft += amp * (Math.sin(wl) + 0.25 * Math.sin(2 * wl + 0.3) + 0.08 * Math.sin(3 * wl));
            sumRight += amp * (Math.sin(wr) + 0.25 * Math.sin(2 * wr + 0.3) + 0.08 * Math.sin(3 * wr));
        }
        const beat = Math.exp(-((t % 2.0) / 0.22)) * Math.sin(2 * Math.PI * 55 * t) * 0.18;
        lpLeft += airCoef * ((rng() * 2 - 1) - lpLeft);
        lpRight += airCoef * ((rng() * 2 - 1) - lpRight);
        const gust = 0.5 + 0.5 * Math.sin(2 * Math.PI * (1 / loopSeconds) * t + 1.0);
        left[i] = sumLeft + beat + lpLeft * 0.05 * gust;
        right[i] = sumRight + beat + lpRight * 0.05 * gust;
    }
    const looped = crossfadeLoop([left, right], L, F);
    return normalize(looped, 0.5);
}

function makeWind(seed, loopSeconds = 12, fadeSeconds = 1.5) {
    const rng = mulberry32(seed);
    const L = Math.round(loopSeconds * SR);
    const F = Math.round(fadeSeconds * SR);
    const n = L + F;
    const left = new Float64Array(n);
    const right = new Float64Array(n);
    const aLow = 1 - Math.exp(-2 * Math.PI * 420 / SR);
    const aHigh = 1 - Math.exp(-2 * Math.PI * 1100 / SR);
    let lowLeft = 0;
    let lowRight = 0;
    let highLeft = 0;
    let highRight = 0;
    for (let i = 0; i < n; i++) {
        const t = i / SR;
        const gust = 0.45
            + 0.22 * Math.sin(2 * Math.PI * (1 / loopSeconds) * t)
            + 0.12 * Math.sin(2 * Math.PI * (3 / loopSeconds) * t + 1.3)
            + 0.06 * Math.sin(2 * Math.PI * (5 / loopSeconds) * t + 0.4);
        lowLeft += aLow * ((rng() * 2 - 1) - lowLeft);
        lowRight += aLow * ((rng() * 2 - 1) - lowRight);
        highLeft += aHigh * (lowLeft - highLeft);
        highRight += aHigh * (lowRight - highRight);
        left[i] = gust * (lowLeft * 0.8 + (lowLeft - highLeft) * 0.5 + highLeft * 0.2);
        right[i] = gust * (lowRight * 0.8 + (lowRight - highRight) * 0.5 + highRight * 0.2);
    }
    const looped = crossfadeLoop([left, right], L, F);
    const gated = looped.map((ch) => {
        const out = new Float64Array(ch.length);
        for (let i = 0; i < ch.length; i++) {
            const g = Math.max(0.0, 0.45
                + 0.22 * Math.sin(2 * Math.PI * (1 / loopSeconds) * (i / SR))
                + 0.12 * Math.sin(2 * Math.PI * (3 / loopSeconds) * (i / SR) + 1.3)
                + 0.06 * Math.sin(2 * Math.PI * (5 / loopSeconds) * (i / SR) + 0.4));
            out[i] = ch[i] * g;
        }
        return out;
    });
    return normalize(gated, 0.5);
}

// ---------------------------------------------------------------------------
// Генерация всех файлов
// ---------------------------------------------------------------------------

console.log('gen_audio: пишу WAV в', OUT_DIR);
const generated = [];

for (let v = 0; v < 3; v++) generated.push(writeWav(`swing_${v + 1}.wav`, makeSwing(1101 + v, v)));
for (let v = 0; v < 3; v++) generated.push(writeWav(`hit_${v + 1}.wav`, makeHit(1201 + v, v)));
for (let v = 0; v < 2; v++) generated.push(writeWav(`wolf_growl_${v + 1}.wav`, makeGrowl(1301 + v, v)));
for (let v = 0; v < 2; v++) generated.push(writeWav(`wolf_hurt_${v + 1}.wav`, makeWolfHurt(1401 + v, v)));
generated.push(writeWav('wolf_death_1.wav', makeWolfDeath(1501)));
for (let v = 0; v < 2; v++) generated.push(writeWav(`player_hurt_${v + 1}.wav`, makePlayerHurt(1601 + v, v)));
generated.push(writeWav('victory_1.wav', makeVictory(1701)));
generated.push(writeWav('defeat_1.wav', makeDefeat(1801)));
generated.push(writeWav('ui_click_1.wav', makeUiClick(1901)));
generated.push(writeWav('ui_confirm_1.wav', makeUiConfirm(2001)));
generated.push(writeWav('ui_deny_1.wav', makeUiDeny(2101)));
generated.push(writeWav('music.wav', makeMusic(2201)));
generated.push(writeWav('wind.wav', makeWind(2301)));

const silent = generated.filter((g) => g.rms < 0.001 || g.peak < 0.02 || g.nonZero === 0);
if (silent.length > 0) {
    console.error('gen_audio: подозрение на тишину:', silent.map((g) => g.fileName).join(', '));
    process.exit(1);
}
console.log(`gen_audio: ok, файлов ${generated.length}, суммарно ${(generated.reduce((s, g) => s + g.frames * g.channelCount * 2 + 44, 0) / 1048576).toFixed(2)} МиБ`);
