import { test, expect } from '@playwright/test';

const DEMO_PASSWORD = process.env.FINDBACK_DEMO_PASSWORD || 'FindBackDemo!2026';

test.describe('FindBack AI End-to-End Recovery & Security Flows', () => {
  test('Public landing page, keyboard focus, and navigation work on desktop and mobile', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByRole('heading', { name: /Find what you lost/i })).toBeVisible();
    await page.keyboard.press('Tab');
    await page.getByRole('link', { name: 'How It Works' }).click();
    await expect(page.getByRole('heading', { name: /How Dual-Stage Recovery Works/i })).toBeVisible();
  });

  test('Complete student -> match lens -> claim -> custodian review -> handover flow', async ({ page }) => {
    // 1. Seed demo data & sign in as demo student Arjun
    await page.goto('/login');
    await page.getByRole('button', { name: /Initialize \/ Verify Demo Dataset/i }).click();
    await page.getByRole('button', { name: /Student \(Owner\)/i }).click();
    await page.getByRole('button', { name: 'Sign In' }).click();

    await expect(page.getByRole('heading', { name: /Personal Recovery Dashboard/i })).toBeVisible();

    // 2. Navigate to Potential Matches and inspect AI Match Lens
    await page.goto('/matches');
    await expect(page.getByText(/Matte Black Wildcraft Laptop Backpack/i)).toBeVisible();
    await page.getByRole('link', { name: /Explain Lens/i }).first().click();
    await expect(page.getByText(/Innovation 3: Explainable AI Match Lens/i })).toBeVisible();

    // 3. Submit Stage 2 private ownership claim
    await page.getByRole('link', { name: /Proceed to Stage 2 Verification/i }).click();
    await page.locator('textarea').first().fill('Red iron-on anime keychain inside front pocket');
    await page.locator('textarea').nth(1).fill('IEEE membership card and silver USB-C hub');
    await page.getByRole('button', { name: /Submit Private Ownership Claim/i }).click();
    await expect(page).toHaveURL(/\/my-claims/);

    // 4. Unauthorized attempt: student cannot access custodian dashboard
    await page.goto('/custodian/dashboard');
    await expect(page).toHaveURL(/\/dashboard/);

    // 5. Sign out and sign in as EEC Custodian
    await page.getByRole('button', { name: /Sign Out/i }).click();
    await page.getByLabel('Email').fill('custodian.demo@eec.edu.in');
    await page.getByLabel('Password').fill(DEMO_PASSWORD);
    await page.getByRole('button', { name: 'Sign In' }).click();
    await expect(page.getByRole('heading', { name: /Authorized Custodian Desk/i })).toBeVisible();

    // 6. Inspect Blind Proof Vault & Approve claim
    await page.getByRole('link', { name: /Inspect Blind Proof Vault/i }).first().click();
    await expect(page.getByText(/Finder Concealed Evidence/i)).toBeVisible();
    await page.locator('textarea').fill('Verified anime keychain and IEEE membership card match.');
    await page.getByRole('button', { name: /Approve Claim & Issue QR Pass/i }).click();
    await expect(page.getByText(/Reference Short Code:/i)).toBeVisible();
  });
});
