export type Flight = (run: () => Promise<unknown>) => Promise<void>;

export function singleFlight(): Flight {
  let running: Promise<void> | null = null;
  let next: (() => Promise<unknown>) | null = null;
  return (run) => {
    next = run;
    if (running) return running;
    running = (async () => {
      try {
        while (next) {
          const current = next;
          next = null;
          await current();
        }
      } finally {
        running = null;
        next = null;
      }
    })();
    return running;
  };
}
