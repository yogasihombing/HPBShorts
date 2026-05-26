import { test, expect } from '@playwright/test';
import { mockUsage, mockHistory, mockAppConfig } from './helpers/mockAiVideoApi';

test('history cards render actions', async ({ page }) => {
  await mockUsage(page, { dailyLimit: 20, usedToday: 3, remainingToday: 17, creditBalance: 9, requireCredit: false });
  await mockAppConfig(page, {});
  await mockHistory(page, {
    jobs: [
      { jobId: 'c1', status: 'completed', prompt: 'Prompt video completed', createdAt: new Date().toISOString(), videoUrl: '/videos/ok.mp4', thumbnailUrl: null },
      { jobId: 'f1', status: 'failed', prompt: 'Prompt video failed', createdAt: new Date().toISOString(), errorCode: 'provider_network_error' },
    ],
  });

  await page.goto('/#app');
  await page.getByRole('button', { name: 'AI Video' }).click();

  await expect(page.getByText('Riwayat Generate')).toBeVisible();
  await expect(page.getByText('Prompt video completed')).toBeVisible();
  await expect(page.getByText('Prompt video failed')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Lihat Hasil' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Coba Lagi' })).toBeVisible();
});
