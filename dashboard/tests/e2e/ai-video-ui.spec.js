import { test, expect } from '@playwright/test';
import { mockUsage, mockHistory, mockAppConfig } from './helpers/mockAiVideoApi';

test('AI Video tab and prompt validation', async ({ page }) => {
  await mockUsage(page, { dailyLimit: 20, usedToday: 0, remainingToday: 20, creditBalance: 10, requireCredit: false });
  await mockHistory(page, { jobs: [] });
  await mockAppConfig(page, {});

  await page.goto('/#app');
  await page.getByRole('button', { name: 'AI Video' }).click();

  await expect(page.getByRole('heading', { name: 'Generate Video AI' })).toBeVisible();
  await expect(page.locator('#prompt-video')).toBeVisible();

  const generateBtn = page.getByRole('button', { name: 'Buat Video' });
  await expect(generateBtn).toBeDisabled();

  await page.locator('#prompt-video').fill('pendek');
  await expect(page.getByText('Prompt minimal 10 karakter.')).toBeVisible();
  await expect(generateBtn).toBeDisabled();

  await page.locator('#prompt-video').fill('Ini adalah prompt yang sudah valid untuk membuat video AI.');
  await expect(generateBtn).toBeEnabled();
});
