// The server stores UTC times without a timezone marker, so add "Z" before parsing.
export function formatTime(iso: string): string {
  const hasZone = /(Z|[+-]\d{2}:\d{2})$/.test(iso);
  return new Date(hasZone ? iso : iso + "Z").toLocaleString();
}