import { useEffect, useState } from "react";
export function useServerClock(serverNow: string | undefined) {
  const [source, setSource] = useState(() => ({
    timestamp: serverNow,
    value: serverNow ? Date.parse(serverNow) : NaN,
  }));
  useEffect(() => {
    if (!serverNow) return;
    const server = Date.parse(serverNow);
    const received = performance.now();
    const timer = window.setInterval(
      () =>
        setSource({
          timestamp: serverNow,
          value: server + performance.now() - received,
        }),
      1000,
    );
    return () => window.clearInterval(timer);
  }, [serverNow]);
  return source.timestamp === serverNow
    ? source.value
    : serverNow
      ? Date.parse(serverNow)
      : NaN;
}
export function useCountdown(
  deadline: string | undefined,
  serverNow: string | undefined,
) {
  const clock = useServerClock(serverNow);
  return deadline && Number.isFinite(clock)
    ? Math.max(0, Math.ceil((Date.parse(deadline) - clock) / 1000))
    : null;
}
