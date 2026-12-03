export function readSocketMessage(raw: unknown, label: string, handle: (message: Record<string, unknown>) => void): void {
  try {
    handle(JSON.parse(String(raw)));
  } catch (err) {
    console.error(label, err);
  }
}
