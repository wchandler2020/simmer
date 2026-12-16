import { useEffect, useState } from "react";

// Ask the browser to keep the screen on while this page is open
export function useWakeLock() {
    const [active, setActive] = useState(false);

    useEffect(() => {
        if (!("wakeLock" in navigator)) return; // unsupported browser: nothing breaks, the screen just may dim
        let lock = null;
        let cancelled = false;

        async function acquire() {
            try {
                lock = await navigator.wakeLock.request("screen");
                if (cancelled) {
                    lock.release();
                    return;
                }
                setActive(true);
                lock.addEventListener("release", () => setActive(false));
            } catch {
                setActive(false); // e.g. low battery mode can refuse it
            }
        }

        // The browser drops the lock whenever you switch tabs; take it back when you return
        function onVisibilityChange() {
            if (document.visibilityState === "visible") acquire();
        }

        acquire();
        document.addEventListener("visibilitychange", onVisibilityChange);
        return () => {
            cancelled = true;
            document.removeEventListener("visibilitychange", onVisibilityChange);
            lock?.release();
        };
    }, []);

    return active;
}