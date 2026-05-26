export async function mockUsage(page, data) {
  await page.route('**/api/ai-video/usage', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(data) });
  });
}

export async function mockGenerate(page, response, status = 200, headers = {}) {
  await page.route('**/api/ai-video/generate', async (route) => {
    await route.fulfill({
      status,
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify(response),
    });
  });
}

export async function mockStatusSequence(page, jobId, sequence) {
  let idx = 0;
  await page.route(`**/api/ai-video/status/${jobId}`, async (route) => {
    const payload = sequence[Math.min(idx, sequence.length - 1)];
    idx += 1;
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(payload) });
  });
}

export async function mockHistory(page, data) {
  await page.route('**/api/ai-video/history**', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(data) });
  });
}

export async function mockAppConfig(page, data = {}) {
  await page.route('**/api/config', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(data) });
  });
}
