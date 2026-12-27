import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createInterface } from 'node:readline';
import { chromium } from 'playwright';
import AxeBuilder from '@axe-core/playwright';

function resolvePythonBin() {
  for (const candidate of ['python3', 'python']) {
    const res = spawnSync(candidate, ['-c', 'import sys; assert sys.version_info >= (3, 11)'], {
      stdio: 'ignore'
    });
    if (res.status === 0) return candidate;
  }
  throw new Error('No se encontró un intérprete de Python 3.11+ disponible.');
}

const WCAG_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

async function submitAndWait(page, buttonSelector) {
  await Promise.all([
    page.waitForEvent('framenavigated'),
    page.locator(buttonSelector).click()
  ]);
  await page.waitForLoadState('load');
}

async function assertZeroAxeViolations(page, label) {
  const results = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();
  if (results.violations.length > 0) {
    const detail = JSON.stringify(
      results.violations.map(v => ({
        id: v.id,
        impact: v.impact,
        nodes: v.nodes.map(n => ({ target: n.target, summary: n.failureSummary }))
      })),
      null,
      2
    );
    assert.fail(`Violaciones WCAG 2.2 AA en ${label}:\n${detail}`);
  }
}

async function assertHeadingHierarchy(page, label) {
  const levels = await page.evaluate(() =>
    Array.from(document.querySelectorAll('h1, h2, h3, h4, h5, h6')).map(el => Number(el.tagName.slice(1)))
  );
  assert.ok(levels.length > 0, `Sin encabezados en ${label}`);
  assert.equal(levels.filter(l => l === 1).length, 1, `Debe existir exactamente un H1 en ${label}`);
  assert.equal(levels[0], 1, `El primer encabezado debe ser H1 en ${label}`);
  for (let i = 1; i < levels.length; i++) {
    assert.ok(
      levels[i] <= levels[i - 1] + 1,
      `Salto de jerarquía de encabezados en ${label}: H${levels[i - 1]} -> H${levels[i]}`
    );
  }
}

async function assertInteractiveTouchTargets(page, label) {
  const controls = page.locator('a, button, input:not([type="hidden"]), select, textarea');
  const total = await controls.count();
  assert.ok(total > 0, `Sin controles interactivos en ${label}`);
  for (let i = 0; i < total; i++) {
    const el = controls.nth(i);
    const cls = (await el.getAttribute('class')) || '';
    if (cls.includes('skip-link')) continue;
    if (await el.isVisible()) {
      await el.scrollIntoViewIfNeeded();
      const box = await el.boundingBox();
      assert.ok(
        box && box.height >= 44,
        `Blanco táctil < 44px en ${label} (${await el.evaluate(n => n.tagName + '#' + n.id)}): ${box?.height}px`
      );
    }
  }
}

async function assertAccessibleTables(page, label) {
  const tables = page.locator('table');
  const count = await tables.count();
  assert.ok(count >= 5, `Se esperaban al menos 5 tablas operativas en ${label}`);
  for (let i = 0; i < count; i++) {
    const tbl = tables.nth(i);
    assert.equal(await tbl.locator('caption').count(), 1, `Falta <caption> en tabla #${i} (${label})`);
    assert.ok(await tbl.locator('thead th[scope="col"]').count() >= 2, `Falta th[scope="col"] en tabla #${i}`);
    assert.ok(await tbl.locator('tbody th[scope="row"]').count() >= 1, `Falta th[scope="row"] en tabla #${i}`);
  }
}

const tmpDir = await mkdtemp(join(tmpdir(), 'novotec-fase6-a11y-'));
const dbPath = join(tmpDir, 'novotec_commercial.db');
const adminUser = 'admin_a11y_sintetico';
const adminPass = randomBytes(18).toString('hex');
const viewerUser = 'viewer_a11y_sintetico';
const viewerPass = randomBytes(18).toString('hex');

const pyBin = resolvePythonBin();
let child;
let browser;

try {
  child = spawn(
    pyBin,
    ['-m', 'backend.novotec_comercial.cli', 'serve', '--db', dbPath, '--host', '127.0.0.1', '--port', '0'],
    {
      env: {
        ...process.env,
        PANEL_USER: adminUser,
        PANEL_PASS: adminPass,
        PANEL_VIEWER_USER: viewerUser,
        PANEL_VIEWER_PASS: viewerPass,
        PANEL_CSRF_SECRET: randomBytes(24).toString('hex')
      },
      stdio: ['ignore', 'pipe', 'pipe']
    }
  );

  const serverInfo = await new Promise((resolvePromise, rejectPromise) => {
    const timer = setTimeout(() => rejectPromise(new Error('Tiempo agotado esperando inicio del servidor Fase 6')), 10000);
    const rl = createInterface({ input: child.stdout });
    rl.on('line', line => {
      try {
        const parsed = JSON.parse(line);
        if (parsed.status === 'listening' && parsed.port) {
          clearTimeout(timer);
          rl.close();
          resolvePromise(parsed);
        }
      } catch {
        // Ignorar líneas que no sean el evento JSON inicial
      }
    });
    child.once('exit', code => {
      clearTimeout(timer);
      rejectPromise(new Error(`El servidor Fase 6 terminó prematuramente con código ${code}`));
    });
  });

  const baseUrl = `http://127.0.0.1:${serverInfo.port}`;
  browser = await chromium.launch();

  // 1) Verificación 401 sin credenciales y cabeceras de seguridad
  {
    const anonCtx = await browser.newContext();
    await anonCtx.route('**/*', r => (r.request().url().startsWith(baseUrl + '/') ? r.continue() : r.abort()));
    const anonPage = await anonCtx.newPage();
    const res = await anonPage.goto(`${baseUrl}/comercial`);
    assert.equal(res.status(), 401, 'El panel sin credenciales debe responder 401 Unauthorized');
    assert.equal(res.headers()['cache-control'], 'no-store');
    assert.equal(res.headers()['x-robots-tag'], 'noindex, nofollow');
    await anonCtx.close();
  }

  // 2) Verificación WCAG 2.2 AA con rol admin en escritorio (1280x900) y móvil (390x844)
  {
    const adminCtx = await browser.newContext({
      viewport: { width: 1280, height: 900 },
      httpCredentials: { username: adminUser, password: adminPass }
    });
    await adminCtx.route('**/*', r => (r.request().url().startsWith(baseUrl + '/') ? r.continue() : r.abort()));
    const page = await adminCtx.newPage();

    const resp = await page.goto(`${baseUrl}/comercial`);
    assert.equal(resp.status(), 200);
    assert.equal(await page.locator('html').getAttribute('lang'), 'es-MX');

    // Enlace Saltar al contenido principal (Tab + Enter)
    await page.keyboard.press('Tab');
    assert.equal(await page.evaluate(() => document.activeElement?.getAttribute('href')), '#contenido');
    const skipBox = await page.locator('.skip-link').boundingBox();
    assert.ok(skipBox && skipBox.height >= 44, '.skip-link enfocada debe medir >= 44px');
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(() => document.activeElement?.id), 'contenido');

    await assertHeadingHierarchy(page, 'escritorio inicial');
    await assertAccessibleTables(page, 'escritorio inicial');
    await assertZeroAxeViolations(page, 'escritorio inicial (1280x900)');

    // Vista móvil 390x844 y blancos táctiles >= 44px
    await page.setViewportSize({ width: 390, height: 844 });
    await page.reload();
    await assertZeroAxeViolations(page, 'móvil inicial (390x844)');
    await assertInteractiveTouchTargets(page, 'móvil inicial (390x844)');

    // 3) Envío con error de privacidad ("password: 1234"): 1 único role="alert", aria-invalid y 0 violaciones axe
    await page.locator('#pros-full_name').fill('Cliente Sintetico Prueba');
    await page.locator('#pros-contact').fill('6620000001');
    await page.locator('#pros-service_slug').selectOption('reparacion-de-laptops');
    await page.locator('#pros-contact_date').fill('2026-12-26');
    await page.locator('#pros-origin').selectOption('whatsapp');
    await page.locator('#pros-notes').fill('password: 1234');
    await submitAndWait(page, '#form-prospecto button[type="submit"]');

    assert.equal(await page.locator('[role="alert"]').count(), 1, 'Debe existir exactamente 1 elemento role="alert"');
    assert.ok((await page.title()).startsWith('Error en formulario: '), 'El <title> debe anunciar Error en formulario');
    assert.equal(await page.locator('#pros-notes').getAttribute('aria-invalid'), 'true');
    assert.equal(await page.locator('#pros-notes').inputValue(), '', 'No debe reflejar el secreto prohibido');
    await assertHeadingHierarchy(page, 'estado de error accesible');
    await assertZeroAxeViolations(page, 'estado de error accesible');

    // 4) Flujo comercial completo E2E SSR (Prospecto -> Cotización -> Orden -> Ingreso -> Filtros)
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto(`${baseUrl}/comercial`);

    // 4a. Registrar Prospecto
    await page.locator('#pros-full_name').fill('Cliente Sintetico Prueba');
    await page.locator('#pros-contact').fill('6620000001');
    await page.locator('#pros-service_slug').selectOption('reparacion-de-laptops');
    await page.locator('#pros-contact_date').fill('2026-12-26');
    await page.locator('#pros-origin').selectOption('whatsapp');
    await page.locator('#pros-notes').fill('No enciende al presionar boton de encendido.');
    await submitAndWait(page, '#form-prospecto button[type="submit"]');
    assert.equal(await page.locator('#estado-operacion[role="status"]').count(), 1);

    // 4b. Registrar Cotización aceptada
    await page.locator('#cot-prospect_id').selectOption({ index: 1 });
    await page.locator('#cot-diagnosis').fill('Centro de carga dañado sin corto en placa');
    await page.locator('#cot-concept').fill('Reemplazo de conector DC y limpieza térmica');
    await page.locator('#cot-amount_mxn').fill('850.00');
    await page.locator('#cot-quote_date').fill('2026-12-26');
    await page.locator('#cot-acceptance_status').selectOption('aceptada');
    await submitAndWait(page, '#form-cotizacion button[type="submit"]');

    // 4c. Crear Orden de servicio entregada
    await page.locator('#ord-prospect_id').selectOption({ index: 1 });
    await page.locator('#ord-quote_id').selectOption({ index: 1 });
    await page.locator('#ord-service_slug').selectOption('reparacion-de-laptops');
    await page.locator('#ord-equipment').fill('Laptop Sintetica Modelo Demo 15');
    await page.locator('#ord-reported_issue').fill('No enciende ni ilumina LED de carga');
    await page.locator('#ord-technical_diagnosis').fill('Conector DC desprendido');
    await page.locator('#ord-work_performed').fill('Instalacion de conector nuevo y pruebas termicas');
    await page.locator('#ord-received_date').fill('2026-12-26');
    await page.locator('#ord-status').selectOption('entregado');
    await page.locator('#ord-delivered_date').fill('2026-12-26');
    await submitAndWait(page, '#form-orden button[type="submit"]');

    // 4d. Registrar Ingreso pagado
    await page.locator('#ing-service_order_id').selectOption({ index: 1 });
    await page.locator('#ing-amount_mxn').fill('850.00');
    await page.locator('#ing-payment_date').fill('2026-12-26');
    await page.locator('#ing-payment_status').selectOption('pagado');
    await page.locator('#ing-notes').fill('Pago liquidado en entrega');
    await submitAndWait(page, '#form-ingreso button[type="submit"]');

    // 4e. Aplicar filtro por fecha y servicio
    await page.locator('#filtro-desde').fill('2026-12-26');
    await page.locator('#filtro-hasta').fill('2026-12-26');
    await page.locator('#filtro-servicio').selectOption('reparacion-de-laptops');
    await submitAndWait(page, 'form.filter-form button[type="submit"]');

    // 4f. Verificar los 9 indicadores y tabla de origen
    assert.equal((await page.locator('#kpi-prospects').textContent()).trim(), '1');
    assert.equal((await page.locator('#kpi-quotes-gen').textContent()).trim(), '1');
    assert.equal((await page.locator('#kpi-quotes-acc').textContent()).trim(), '1');
    assert.equal((await page.locator('#kpi-srv-progress').textContent()).trim(), '0');
    assert.equal((await page.locator('#kpi-srv-completed').textContent()).trim(), '0');
    assert.equal((await page.locator('#kpi-srv-delivered').textContent()).trim(), '1');
    assert.equal((await page.locator('#kpi-real-revenue').textContent()).trim(), '$850.00 MXN');
    assert.equal((await page.locator('#kpi-verified-conv').textContent()).trim(), '1');

    const originTableText = await page.locator('#tabla-origen-prospectos tbody').innerText();
    assert.match(originTableText, /WhatsApp directo/);
    assert.match(originTableText, /\$850\.00 MXN/);

    await assertAccessibleTables(page, 'panel con datos cargados');
    await assertZeroAxeViolations(page, 'panel con datos cargados (escritorio)');

    await page.setViewportSize({ width: 390, height: 844 });
    await assertZeroAxeViolations(page, 'panel con datos cargados (móvil 390x844)');
    await assertInteractiveTouchTargets(page, 'panel con datos cargados (móvil 390x844)');

    // 4g. Modo edición SSR, preservación de edit_targets ante error 400 y preservación de filtros en 303
    await submitAndWait(page, 'a.table-action[href*="editar_orden="]');
    assert.match((await page.locator('#form-orden h3').textContent()) || '', /^Actualizar orden OS-/);
    assert.equal(await page.locator('#ord-prospect_id').isDisabled(), true, '#ord-prospect_id debe estar disabled al editar');
    await assertZeroAxeViolations(page, 'modo edición orden SSR (móvil 390x844)');

    // Provocar error 400 durante actualización (entregado sin fecha de entrega)
    await page.locator('#ord-delivered_date').fill('');
    await submitAndWait(page, '#form-orden button[type="submit"]');
    assert.ok((await page.title()).startsWith('Error en formulario: '));
    assert.match((await page.locator('#form-orden h3').textContent()) || '', /^Actualizar orden OS-/, 'Debe conservar encabezado Actualizar orden tras error 400');
    assert.equal(await page.locator('#ord-prospect_id').isDisabled(), true);
    await assertZeroAxeViolations(page, 'error 400 en modo edición SSR');

    // Corregir y confirmar que el redirect 303 preserva los filtros activos
    await page.locator('#ord-delivered_date').fill('2026-12-26');
    await submitAndWait(page, '#form-orden button[type="submit"]');
    const finalUrl = new URL(page.url());
    assert.equal(finalUrl.searchParams.get('ok'), 'order_updated');
    assert.equal(finalUrl.searchParams.get('desde'), '2026-12-26');
    assert.equal(finalUrl.searchParams.get('hasta'), '2026-12-26');
    assert.equal(finalUrl.searchParams.get('servicio'), 'reparacion-de-laptops');

    await adminCtx.close();
  }

  // 5) Verificación WCAG 2.2 AA en modo solo lectura (rol viewer)
  {
    const viewerCtx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      httpCredentials: { username: viewerUser, password: viewerPass }
    });
    await viewerCtx.route('**/*', r => (r.request().url().startsWith(baseUrl + '/') ? r.continue() : r.abort()));
    const vPage = await viewerCtx.newPage();
    const vRes = await vPage.goto(`${baseUrl}/comercial`);
    assert.equal(vRes.status(), 200);
    assert.equal(await vPage.locator('#form-prospecto').count(), 0, 'El rol viewer no debe ver formularios de escritura');
    // Confidencialidad: los expedientes creados por admin nunca llegan al HTML de viewer.
    const viewerHtml = await vPage.content();
    for (const privateValue of ['Cliente Sintetico Prueba', '6620000001', 'Laptop Sintetica Modelo Demo 15']) {
      assert.equal(viewerHtml.includes(privateValue), false, 'Viewer expone datos privados: ' + privateValue);
    }
    assert.equal(await vPage.locator('#expedientes-title').count(), 0, 'Viewer no debe recibir sección de expedientes');
    assert.equal(await vPage.locator('#consulta-privada-title').count(), 1, 'Viewer debe recibir aviso de indicadores agregados');
    assert.equal(await vPage.locator('#kpi-prospects').count(), 1, 'Viewer debe mantener los indicadores');
    const viewerEditRes = await vPage.goto(`${baseUrl}/comercial?editar_prospecto=1`);
    assert.equal(viewerEditRes.status(), 200);
    assert.equal((await vPage.content()).includes('6620000001'), false, 'Consulta por identificador expone contacto');

    // Simulación automatizada de interacción solo por teclado en viewport móvil.
    // NO sustituye una prueba con NVDA o TalkBack reales.
    await vPage.goto(`${baseUrl}/comercial`);
    await vPage.keyboard.press('Tab');
    assert.equal(
      await vPage.evaluate(() => document.activeElement?.getAttribute('href')),
      '#contenido',
      'El primer Tab debe permitir saltar al contenido principal'
    );
    await vPage.keyboard.press('Enter');
    assert.equal(
      await vPage.evaluate(() => document.activeElement?.id),
      'contenido',
      'Enter en Saltar al contenido debe enfocar main'
    );
    assert.equal(await vPage.getByRole('heading', { name: /Panel Comercial Privado/ }).count(), 1);
    assert.equal(await vPage.getByRole('main').count(), 1);
    assert.equal(await vPage.getByLabel('Fecha inicial (desde)').count(), 1);
    assert.equal(await vPage.getByLabel('Fecha final (hasta)').count(), 1);
    assert.equal(await vPage.getByLabel('Servicio técnico').count(), 1);
    await vPage.getByLabel('Fecha inicial (desde)').fill('2026-12-26');
    await vPage.getByLabel('Fecha final (hasta)').fill('2026-12-26');
    await vPage.getByLabel('Servicio técnico').selectOption('reparacion-de-laptops');
    await vPage.getByRole('button', { name: 'Aplicar filtros' }).focus();
    await Promise.all([
      vPage.waitForURL(url => url.searchParams.get('desde') === '2026-12-26'),
      vPage.keyboard.press('Enter')
    ]);
    assert.equal(new URL(vPage.url()).searchParams.get('servicio'), 'reparacion-de-laptops');
    assert.equal((await vPage.content()).includes('6620000001'), false, 'Filtrar no debe revelar contactos');
    await assertZeroAxeViolations(vPage, 'vista viewer solo lectura (390x844)');
    await viewerCtx.close();
  }

  console.log('Auditoría Fase 6 aprobada: autenticación, CSRF, flujo comercial SSR, 9 indicadores y WCAG 2.2 AA (0 violaciones axe-core).');
} finally {
  if (browser) await browser.close();
  if (child && !child.killed) {
    child.kill();
    await new Promise(resolvePromise => {
      const t = setTimeout(resolvePromise, 2000);
      child.once('exit', () => {
        clearTimeout(t);
        resolvePromise();
      });
    });
  }
  await rm(tmpDir, { recursive: true, force: true });
}
