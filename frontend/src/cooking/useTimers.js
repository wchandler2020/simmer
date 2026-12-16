import { useEffect, useRef, useState } from "react";

import { playChime } from "./timers.js";

// Several named timers at once: { [key]: { label, endsAt, remaining, running, done } }
export function useTimers() {
    const [timers, setTimers] = useState({});
    const [now, setNow] = useState(0);
    const timersRef = useRef(timers);

    useEffect(() => {
        timersRef.current = timers; // lets the interval below see the latest timers
    }, [timers]);

    const anyRunning = Object.values(timers).some((t) => t.running);

    // Tick only while something is running; a stopped kitchen uses no CPU
    useEffect(() => {
        if (!anyRunning) return;
        const id = setInterval(() => {
            const t = Date.now();
            setNow(t);
            const finished = Object.entries(timersRef.current)
                .filter(([, timer]) => timer.running && timer.endsAt <= t)
                .map(([key]) => key);
            if (finished.length) {
                playChime();
                navigator.vibrate?.([300, 150, 300]); // phones only; ignored elsewhere
                setTimers((prev) => {
                    const next = { ...prev };
                    finished.forEach((key) => {
                        next[key] = { ...next[key], running: false, remaining: 0, done: true };
                    });
                    return next;
                });
            }
        }, 250);
        return () => clearInterval(id);
    }, [anyRunning]);

    function update(key, fn) {
        setTimers((prev) => (prev[key] ? { ...prev, [key]: fn(prev[key]) } : prev));
    }

    return {
        list: Object.entries(timers),
        get: (key) => timers[key],
        remaining: (key) => {
            const t = timers[key];
            if (!t) return 0;
            return t.running ? Math.max(0, t.endsAt - now) : t.remaining;
        },
        start(key, ms, label) {
            const t = Date.now();
            setNow(t);
            setTimers((prev) => ({ ...prev, [key]: { label, endsAt: t + ms, remaining: ms, running: true, done: false } }));
        },
        pause(key) {
            update(key, (timer) => ({ ...timer, running: false, remaining: Math.max(0, timer.endsAt - Date.now()) }));
        },
        resume(key) {
            const t = Date.now();
            setNow(t);
            update(key, (timer) => ({ ...timer, running: true, endsAt: t + timer.remaining }));
        },
        reset(key) {
            setTimers((prev) => {
                const next = { ...prev };
                delete next[key];
                return next;
            });
        },
    };
}