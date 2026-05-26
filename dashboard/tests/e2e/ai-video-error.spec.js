import { test, expect } from '@playwright/test';
import { mockUsage, mockGenerate, mockStatusSequence, mockHistory, mockAppConfig } from './helpers/mockAiVideoApi';

test('daily limit and insufficient credit UI', async ({ page }) => {
  await mockHistory(page, { jobs: [] });
  await mockUsage(page, { dailyLimit: 20, usedToday: 20, remainingToday: 0, creditBalance: 0, requireCredit: true });
  await mockAppConfig(page, {});

  await page.goto('/#app');
  await page.getByRole('button', { name: 'AI Video' }).click();
  await expect(page.getByText('Batas generate video hari ini sudah tercapai.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Buat Video' })).toBeDisabled();
});

test('safety rejected hides retry direct action', async ({ page }) => {
  const jobId = 'job-e2e-fail';
  await mockUsage(page, { dailyLimit: 20, usedToday: 2, remainingToday: 18, creditBalance: 10, requireCredit: false });
  await mockHistory(page, { jobs: [] });
  await mockAppConfig(page, {});
  await mockGenerate(page, { jobId, status: 'queued' });
  await mockStatusSequence(page, jobId, [
    { jobId, status: 'failed', progress: 100, errorCode: 'safety_rejected', errorMessage: 'Prompt ditolak oleh sistem keamanan AI.', createdAt: new Date().toISOString() },
  ]);

  await page.goto('/#app');
  await page.getByRole('button', { name: 'AI Video' }).click();
  await page.locator('#prompt-video').fill('Prompt valid tapi akan dimock gagal safety.');
  await page.getByRole('button', { name: 'Buat Video' }).click();

  await expect(page.getByText('Prompt ditolak oleh sistem keamanan AI.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Edit Prompt' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Coba Lagi' })).toHaveCount(0);
});
