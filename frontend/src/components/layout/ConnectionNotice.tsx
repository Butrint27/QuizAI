import { useSyncExternalStore } from "react";
const subscribe = (callback: () => void) => {
  window.addEventListener("offline", callback);
  window.addEventListener("online", callback);
  return () => {
    window.removeEventListener("offline", callback);
    window.removeEventListener("online", callback);
  };
};
export function ConnectionNotice() {
  const online = useSyncExternalStore(subscribe, () => navigator.onLine);
  return online ? null : (
    <div className="notice" role="alert">
      You are offline. Previously saved work remains on the server. New answers
      and changes are not saved until your connection returns. Your server
      deadline continues.
    </div>
  );
}
