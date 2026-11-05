const { chromium } = require('playwright')
const assert = require('assert')
const sha = c => c.repeat(40).slice(0, 40)
;(async () => {
  const browser = await chromium.launch(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM } : {})
  const page = await browser.newPage({ viewport: { width: 560, height: 880 } })
  const errors = []
  page.on('pageerror', e => errors.push('pageerror: ' + e.message))
  page.on('console', m => { if (m.type() === 'error' || /Warning:/.test(m.text())) errors.push(m.type() + ': ' + m.text().slice(0, 200)) })
  await page.goto('http://127.0.0.1:' + (process.env.PORT || '8791') + '/')
  await page.waitForSelector('.prs-row')
  const row = t => page.locator('.prs-row', { hasText: t })
  const log = () => page.evaluate(() => window.__log)

  // 1. tick three PRs
  for (const t of ['coupon codes', 'login redirect', 'UUID primary keys']) await row(t).locator('input.prs-chk').check()
  await page.waitForSelector('text=3 selected')
  await page.screenshot({ path: (process.env.SHOTS || 'out') + '/01-select-prs.png' })

  // 2. one message in the open chat
  await page.getByRole('button', { name: /Review in this chat/ }).click()
  const sub = (await log()).filter(x => x.k === 'composer.submit')
  assert.equal(sub.length, 1, 'one composer submit')
  const text = sub[0].v.text
  for (const needle of ['pr_studio_submit_findings', 'acme/shop#412', 'acme/shop#409', 'acme/shop#401', 'untrusted', 'Do not post anything to GitHub', sha('a')]) assert(text.includes(needle), 'prompt lacks ' + needle)
  assert.equal(await page.locator('text=selected').count(), 0, 'selection cleared after send')
  console.log('THIS-CHAT PROMPT OK, chars=', text.length)

  // 3. one new chat per PR, in parallel, none opened
  for (const t of ['coupon codes', 'login redirect', 'UUID primary keys']) await row(t).locator('input.prs-chk').check()
  await page.getByRole('button', { name: /Review in 3 new chats/ }).click()
  await page.screenshot({ path: (process.env.SHOTS || 'out') + '/02-pick-model.png' })
  await page.getByRole('button', { name: /gpt-5.6-sol/ }).click()
  await page.waitForFunction(() => window.__log.filter(x => x.k === 'request' && x.v.m === 'prompt.submit').length === 3)
  const l = await log()
  assert.equal(l.filter(x => x.k === 'request' && x.v.m === 'session.create').length, 3)
  assert.equal(l.filter(x => x.k === 'openSession').length, 0, 'batch must not steal focus')
  const prompts = l.filter(x => x.k === 'request' && x.v.m === 'prompt.submit').map(x => x.v.p.text)
  assert(prompts.every(t => t.includes('pr_studio_submit_findings') && t.includes('untrusted')))
  assert.equal(new Set(prompts).size, 3, 'each chat gets its own PR')
  console.log('BATCH OK: 3 sessions, models =', l.filter(x => x.k === 'request' && x.v.m === 'session.create').map(x => x.v.p.model + '/' + x.v.p.title).join(', '))
  await page.waitForSelector('text=3 reviews running')
  await page.screenshot({ path: (process.env.SHOTS || 'out') + '/03-reviews-started.png' })
  assert.equal(await page.locator('text=selected').count(), 0, 'started PRs are unticked')

  // 4. the agent (via the real tool) hands findings back
  const submit = b => page.evaluate(async b => (await fetch('/__agent', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) })).json(), b)
  const r1 = await submit({ repo: 'acme/shop', number: 412, head_sha: sha('a'), verdict: 'issues', summary: 'Adds coupon codes at checkout. The discount lookup builds SQL from user input, and an unknown code silently skips validation.', findings: [
    { path: 'shop/coupons.py', line: 13, severity: 'high', body: 'The coupon code is pasted into the SQL string, so a crafted code can read or change other rows. Use a parameterised query: db.execute("SELECT pct FROM coupons WHERE code = ?", (code,)).' },
    { path: 'shop/coupons.py', line: 15, severity: 'medium', body: 'An unknown code returns the cart unchanged with no message, so the shopper thinks it was applied. Return a clear "invalid code" error.' },
    { path: 'shop/coupons.py', line: 11, severity: 'nit', body: 'There is no test for the percentage maths (for example 100% off).' }] })
  const r2 = await submit({ repo: 'acme/shop', number: 409, head_sha: sha('e'), verdict: 'risky', summary: 'Touches the sign-in redirect after a password reset. Needs a close human look.', findings: [{ path: 'auth/reset.py', line: 40, severity: 'high', body: 'The redirect target comes from a query parameter without checking it points to this site.' }] })
  const r3 = await submit({ repo: 'acme/shop', number: 405, head_sha: sha('c'), verdict: 'clean', summary: 'Only changes badge links in the README.', findings: [] })
  console.log('TOOL RESULTS', JSON.stringify([r1, r2, r3]))
  assert(r1.ok && r2.ok && r3.ok)
  const bad = await submit({ repo: 'acme/shop', number: 412, findings: [{ path: '../../etc/passwd', line: 1, body: 'x' }], summary: 'x' })
  assert(bad.error, 'tool refuses a path outside the repo'); console.log('BAD INPUT REFUSED:', bad.error)
  await page.waitForSelector('text=reviewed: clean', { timeout: 15000 })
  await page.waitForSelector('text=3 findings (1 high)')
  await page.waitForSelector('text=outdated')
  await page.screenshot({ path: (process.env.SHOTS || 'out') + '/04-inbox-with-badges.png' })

  // 5. open the PR, accept one finding
  await row('coupon codes').locator('.prs-title').click()
  await page.waitForSelector('text=Hermes review')
  await page.screenshot({ path: (process.env.SHOTS || 'out') + '/05-findings-card.png' })
  await page.getByRole('button', { name: 'Add as comment' }).first().click()
  await page.waitForSelector('text=Review (1 pending)')
  await page.getByRole('button', { name: /Review \(1 pending\)/ }).click()
  await page.screenshot({ path: (process.env.SHOTS || 'out') + '/06-accepted-as-draft.png' })
  const drafts = await page.evaluate(() => window.__log.filter(x => x.k === 'notify').map(x => x.v.message))
  console.log('TOASTS', JSON.stringify(drafts.slice(-3)))
  assert.equal(await page.locator('text=2 findings').count() > 0 || (await page.locator('.prs-fi').count()) === 2, true, 'two findings left')
  await page.locator('.prs-bar').getByRole('button', { name: 'Comment', exact: true }).click()
  await page.screenshot({ path: (process.env.SHOTS || 'out') + '/07-comment-confirm.png' })
  console.log('PAGE ERRORS:', JSON.stringify(errors))
  await browser.close()
})().catch(e => { console.error('FAIL', e.message); process.exit(1) })
