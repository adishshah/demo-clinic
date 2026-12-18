import { test, expect, type Page } from '@playwright/test';
import { dismissToasts } from '../fixtures/helpers';

// The 10-step client demo, end to end against the REAL backend (no mocks):
// patient chat -> booking -> admin sees it -> payment -> reschedule -> cancel -> FAQ -> handoff -> notifications.
// Run:  (backend :8001 and frontend :3000 running)   cd tests && npx playwright test
// Needs a seeded DB; any run leaves extra demo bookings - use the dashboard "Reset demo data" button afterwards.

function openDay(minOffset: number): string {
  const d = new Date();
  d.setDate(d.getDate() + minOffset);
  while (d.getDay() === 0) d.setDate(d.getDate() + 1); // clinic closed Sundays
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

async function say(page: Page, text: string) {
  await page.getByTestId('chat-input').fill(text);
  await page.getByTestId('chat-send-button').click();
  await expect(page.getByTestId('chat-typing-indicator')).toHaveCount(0);
}

async function pickFirstFreeSlot(page: Page): Promise<string> {
  const slot = page.locator('[data-testid^="chat-slot-"]:not([disabled])').last();
  await expect(slot).toBeVisible();
  const testid = (await slot.getAttribute('data-testid'))!;
  await slot.click();
  await expect(page.getByTestId('chat-typing-indicator')).toHaveCount(0);
  return testid.replace('chat-slot-', '');
}

async function adminLogin(page: Page) {
  await page.goto('/admin/login');
  await page.getByTestId('admin-login-fill-demo').click();
  await page.getByTestId('admin-login-submit').click();
  await expect(page.getByTestId('admin-shell')).toBeVisible();
}

test.describe.configure({ mode: 'serial' });

test('patient books, pays, reschedules and cancels - admin dashboard stays in sync', async ({ page }) => {
  await dismissToasts(page);

  // 1-2. Patient opens the simulator; it is clearly labelled as a simulation
  await page.goto('/patient');
  await expect(page.getByTestId('patient-demo-banner')).toContainText(/simulated/i);

  // 3. Book: doctor -> date -> slot -> name -> phone
  await page.getByTestId('chat-quick-book-appointment').click();
  await expect(page.getByTestId('chat-card-doctors')).toBeVisible();
  await page.getByTestId('chat-card-doctors').getByText('Dr. Rajesh Sharma').click();
  await say(page, openDay(3));
  const bookedTime = await pickFirstFreeSlot(page);
  await say(page, 'Playwright Demo Patient');
  await say(page, `9${Math.floor(100000000 + Math.random() * 899999999)}`);
  await expect(page.getByTestId('chat-booking-ref').last()).toBeVisible();
  const ref = ((await page.getByTestId('chat-booking-ref').last().textContent()) ?? '').trim();
  expect(ref).toMatch(/^NC-[A-Z0-9]{6}$/);

  // 4. Demo-only payment (labelled), then confirm it
  await expect(page.getByTestId('chat-payment-demo-badge').last()).toContainText(/DEMO/);
  await page.getByTestId('chat-payment-simulate-button').last().click();
  await expect(page.getByTestId('chat-card-payment').last().getByTestId('chat-status-paid')).toBeVisible();

  // 5. Admin sees the booking + payment
  await adminLogin(page);
  await page.goto('/admin/appointments');
  await page.getByTestId('appointment-search-input').fill(ref);
  await expect(page.getByTestId(`appointment-row-${ref}`)).toBeVisible();
  await expect(page.getByTestId(`appointment-status-${ref}`)).toHaveText('confirmed');
  await page.goto('/admin/payments');
  await page.getByTestId('payment-search-input').fill(ref);
  await expect(page.getByTestId('payments-table-body')).toContainText('paid');

  // 6. Patient reschedules -> backend moves the slot
  await page.goto('/patient');
  await say(page, `reschedule ${ref}`);
  await say(page, openDay(5));
  const newTime = await pickFirstFreeSlot(page);
  await expect(page.getByTestId('chat-bubble-bot').last()).toContainText(/Updated/);
  const moved = await (await page.request.get(`/api/admin/appointments?q=${ref}`)).json();
  expect(moved[0].date).toBe(openDay(5));
  expect(moved[0].time).toBe(newTime);
  expect(moved[0].time === bookedTime && moved[0].date === openDay(3)).toBe(false);

  // 7. Patient cancels -> status flips on the dashboard
  await say(page, `cancel my appointment ${ref}`);
  await expect(page.getByTestId('chat-bubble-bot').last()).toContainText(/cancelled/i);
  await page.goto('/admin/appointments');
  await page.getByTestId('appointment-search-input').fill(ref);
  await expect(page.getByTestId(`appointment-status-${ref}`)).toHaveText('cancelled');

  // 8. Notification history recorded every step (internal log - nothing is sent)
  await page.goto('/admin/notifications');
  for (const type of ['booking_confirmation', 'payment_received', 'reschedule', 'cancellation']) {
    await expect(page.getByTestId(`notification-row-${type}`).first()).toBeVisible();
  }
});

test('FAQ answers and human handoff reach the admin queue', async ({ page }) => {
  await page.goto('/patient');
  await say(page, 'what are the clinic timings?');
  await expect(page.getByTestId('chat-bubble-bot').last()).toContainText('9:00 AM');

  const unique = `Do you sell mangoes ${Date.now()}`;
  await say(page, unique);
  await expect(page.getByTestId('chat-card-handoff').last()).toContainText(/front-desk queue/i);

  await adminLogin(page);
  await page.goto('/admin/enquiries');
  const item = page.locator('[data-testid^="enquiry-"]', { hasText: unique }).first();
  await expect(item).toBeVisible();
  await item.getByRole('button', { name: /mark resolved/i }).click();
  await page.getByTestId('resolve-note-input').fill('Answered by phone');
  await page.getByTestId('resolve-confirm').click();
  await expect(page.locator('[data-testid^="enquiry-"]', { hasText: unique })).toHaveCount(0); // gone from "Open"
});

test('chat reset starts a clean conversation and "Menu" never breaks it', async ({ page }) => {
  await page.goto('/patient');
  await page.getByTestId('chat-quick-book-appointment').click();
  await expect(page.getByTestId('chat-card-doctors')).toBeVisible();
  await say(page, 'menu');                                  // regression: used to be an HTTP 500
  await expect(page.getByTestId('chat-bubble-bot').last()).toContainText('Namaste');
  await page.getByTestId('chat-reset-button').click();
  await expect(page.getByTestId('chat-bubble-user')).toHaveCount(0);
});

test('admin can edit a split-shift doctor without losing the evening clinic', async ({ page }) => {
  await adminLogin(page);
  await page.goto('/admin/doctors');
  await page.getByTestId('edit-doctor-dr-rajesh-sharma').click();
  await expect(page.getByTestId('schedule-start-mon-2')).toHaveValue('16:00'); // second (evening) shift is shown
  await page.getByTestId('doctor-dialog-cancel').click();
});
