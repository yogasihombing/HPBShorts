export function getClipPackage(clip, platform) {
  const packages = clip?.platform_packages;
  if (!packages || typeof packages !== 'object') return null;
  const item = packages[platform];
  if (!item || typeof item !== 'object') return null;
  return item;
}

export function packageSourceLabel(source) {
  const normalized = String(source || '').toLowerCase();
  if (normalized === 'manual') return 'Edited';
  if (normalized === 'static_fallback') return 'Fallback';
  if (normalized === 'ai') return 'AI';
  return 'Unknown';
}

export function normalizeHashtagInput(text) {
  return String(text || '')
    .split(/[,\s]+/)
    .map((token) => token.trim())
    .filter(Boolean)
    .map((token) => (token.startsWith('#') ? token : `#${token}`));
}
