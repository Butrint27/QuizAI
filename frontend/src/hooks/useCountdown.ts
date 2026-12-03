import { useEffect, useState } from "react";
export function remainingSeconds(
  deadline: string,
  serverNow: string,
  elapsedMilliseconds: number,
) {
  return Math.max(
    0,
    Math.ceil(
      (Date.parse(deadline) - Date.parse(serverNow) - elapsedMilliseconds) /
        1000,
    ),
  );
}
export function useCountdown(deadline?: string, serverNow?: string) {
  const [remaining, setRemaining] = useState<number | null>(null);
  useEffect(() => {
    if (!deadline || !serverNow) return;
    const received = performance.now();
    const tick = () =>
      setRemaining(
        remainingSeconds(deadline, serverNow, performance.now() - received),
      );
    tick();
    const interval = setInterval(tick, 250);
    return () => clearInterval(interval);
  }, [deadline, serverNow]);
  return remaining;
}
