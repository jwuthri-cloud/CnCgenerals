/** Short browser name from a user-agent string. The app's browser pane is named, because it is not a real browser run. */
export function browserName(userAgent: string): string {
  const version = (pattern: RegExp): string | null => pattern.exec(userAgent)?.[1] ?? null;
  const chromium = version(/Chrome\/(\d+)/);
  if (userAgent.includes('Claude/')) return `App pane (Chromium ${chromium})`;
  const edge = version(/Edg\/(\d+)/);
  if (edge !== null) return `Edge ${edge}`;
  if (chromium !== null) return `Chrome ${chromium}`;
  const firefox = version(/Firefox\/(\d+)/);
  if (firefox !== null) return `Firefox ${firefox}`;
  const safari = version(/Version\/([\d.]+).*Safari\//);
  if (safari !== null) return `Safari ${safari}`;
  return userAgent;
}
