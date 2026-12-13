import { useEffect, useState } from "react";

export interface Loaded<T> {
  data: T | null;
  failed: boolean;
}

export function useApi<T>(
  load: () => Promise<T>,
  interval?: number,
): Loaded<T> {
  const [data, setData] = useState<T | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    const refresh = () => {
      void load()
        .then((result) => {
          if (!active) return;
          setData(result);
          setFailed(false);
        })
        .catch(() => {
          if (active) setFailed(true);
        });
    };
    refresh();
    const timer =
      interval === undefined ? undefined : setInterval(refresh, interval);
    return () => {
      active = false;
      if (timer !== undefined) clearInterval(timer);
    };
  }, [load, interval]);

  return { data, failed };
}
