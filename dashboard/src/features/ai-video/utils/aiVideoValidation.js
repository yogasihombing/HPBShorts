export const validatePrompt = (prompt) => {
  const value = String(prompt || '').trim();
  if (!value) return 'Prompt wajib diisi.';
  if (value.length < 10) return 'Prompt minimal 10 karakter.';
  if (value.length > 1000) return 'Prompt maksimal 1000 karakter.';
  return '';
};
