import { test, expect } from '@playwright/test';
import { mockUsage, mockGenerate, mockStatusSequence, mockHistory, mockAppConfig } from './helpers/mockAiVideoApi';

test('generate flow processing to completed', async ({ page }) => {
  const jobId = 'job-e2e-1';
  await mockUsage(page, { dailyLimit: 20, usedToday: 1, remainingToday: 19, creditBalance: 10, requireCredit: false });
  await mockHistory(page, { jobs: [] });
  await mockAppConfig(page, {});
  await mockGenerate(page, { jobId, status: 'queued' });
  await mockStatusSequence(page, jobId, [
    { jobId, status: 'processing', progress: 25, videoUrl: null, thumbnailUrl: null, errorMessage: null, createdAt: new Date().toISOString() },
    { jobId, status: 'completed', progress: 100, videoUrl: '/videos/ai_video_job-e2e-1/result.mp4', thumbnailUrl: null, errorMessage: null, createdAt: new Date().toISOString() },
  ]);

  await page.goto('/#app');
  await page.getByRole('button', { name: 'AI Video' }).click();

  await page.locator('#prompt-video').fill('Ini adalah prompt valid untuk testing generate fallback mode.');
  await page.getByRole('button', { name: 'Buat Video' }).click();

  await expect(page.getByText('Video sedang dibuat...')).toBeVisible();
  await expect(page.getByText('Video berhasil dibuat')).toBeVisible({ timeout: 10000 });
  await expect(page.getByRole('button', { name: 'Download' })).toBeVisible();
});
