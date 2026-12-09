export interface SavedPrefs {
  muted: boolean;
  bestTimeSeconds: number | null;
}

const PREFS_KEY = 'christmas-2026:jigsaw-3d:prefs:v1';
let memoryValue: string | null = null;

export function loadPrefs(): SavedPrefs {
  const defaults = { muted: false, bestTimeSeconds: null };
  let raw = memoryValue;
  try {
    raw = window.localStorage.getItem(PREFS_KEY) ?? raw;
  } catch {
    // Keep the in-page value when storage is blocked.
  }

  if (!raw) return defaults;
  try {
    const parsed = JSON.parse(raw) as Partial<SavedPrefs> | null;
    return {
      muted: parsed?.muted === true,
      bestTimeSeconds: typeof parsed?.bestTimeSeconds === 'number' &&
        Number.isFinite(parsed.bestTimeSeconds) && parsed.bestTimeSeconds >= 0
        ? parsed.bestTimeSeconds : null,
    };
  } catch {
    return defaults;
  }
}

export function savePrefs(prefs: SavedPrefs): void {
  memoryValue = JSON.stringify(prefs);
  try {
    window.localStorage.setItem(PREFS_KEY, memoryValue);
  } catch {
    // The game remains playable with in-page preferences.
  }
}
