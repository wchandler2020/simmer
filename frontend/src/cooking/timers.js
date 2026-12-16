// 600000 -> "10:00", 3723000 -> "1:02:03"
export function formatDuration(ms) {
    const total = Math.ceil(ms / 1000); // 0.4s left still shows 0:01, so it never reads "0:00" early
    const h = Math.floor(total / 3600);
    const m = Math.floor((total % 3600) / 60);
    const s = total % 60;
    const pad = (n) => String(n).padStart(2, "0");
    return h ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`;
}

// A short three-note chime, generated with the Web Audio API (no sound file needed)
export function playChime() {
    try {
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        [0, 0.35, 0.7].forEach((offset) => {
            const osc = ctx.createOscillator();
            const gain = ctx.createGain();
            osc.frequency.value = 880; // an A, clear but not harsh
            osc.connect(gain);
            gain.connect(ctx.destination);
            gain.gain.setValueAtTime(0.25, ctx.currentTime + offset);
            gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + offset + 0.3);
            osc.start(ctx.currentTime + offset);
            osc.stop(ctx.currentTime + offset + 0.3);
        });
        setTimeout(() => ctx.close(), 1500);
    } catch {
        // No audio available (rare); the visual alert still shows
    }
}