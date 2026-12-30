import assert from 'node:assert/strict';
import { readFile, readdir, stat } from 'node:fs/promises';
import { createServer } from 'node:http';
import { join, resolve, sep } from 'node:path';
import { chromium } from 'playwright';
import AxeBuilder from '@axe-core/playwright';

const root = resolve('dist');
const slugs = ['reparacion-de-laptops','reparacion-de-computadoras','optimizacion-de-computadoras','eliminacion-de-virus','instalacion-de-windows','recuperacion-de-datos','soporte-tecnico-remoto','redes-wifi'];
const routes = ['/', '/nvda-expert/', ...slugs.map(s => '/' + s + '/')];
const origin = 'https://novotec.mx';

const forbiddenDistExt = /\.(db|db-wal|db-shm|sqlite|sqlite3|py|env|sql)$/i;
async function verifyDistSecurity(dir, relPrefix = '') {
  const entries = await readdir(dir, { withFileTypes: true });
  for (const entry of entries) {
    const relPath = `${relPrefix}/${entry.name}`;
    assert.ok(!/(^|\/)comercial(\/|$|\.)/i.test(relPath), 'Ruta privada prohibida en dist: ' + relPath);
    assert.ok(!forbiddenDistExt.test(entry.name) && !/^\.env(\.|$)/i.test(entry.name), 'Archivo privado prohibido en dist: ' + relPath);
    if (entry.isDirectory()) {
      await verifyDistSecurity(join(dir, entry.name), relPath);
    }
  }
}
await verifyDistSecurity(root);

const robots = await readFile(join(root,'robots.txt'),'utf8');
assert.match(robots,/Allow:\s*\//);
assert.match(robots,/Sitemap:\s*https:\/\/novotec\.mx\/sitemap-index\.xml/);
const index = await readFile(join(root,'sitemap-index.xml'),'utf8');
const maps = (await readdir(root)).filter(n => /^sitemap-\d+\.xml$/.test(n));
assert.ok(maps.length > 0,'Sitemap sin páginas');
const sitemap = (await Promise.all(maps.map(n => readFile(join(root,n),'utf8')))).join('\n');
for (const map of maps) assert.ok(index.includes(origin + '/' + map), 'Sitemap no referenciado: ' + map);
for (const route of routes) assert.ok(sitemap.includes('<loc>'+origin+route+'</loc>'),'Falta en sitemap: '+route);
assert.ok(!sitemap.includes(origin+'/404'),'404 incluida en sitemap');

const types = {'.html':'text/html; charset=utf-8','.js':'text/javascript','.css':'text/css','.svg':'image/svg+xml','.webp':'image/webp','.png':'image/png','.xml':'application/xml','.woff2':'font/woff2','.pdf':'application/pdf'};
const server = createServer(async (req,res) => {
  try {
    const pathname = decodeURIComponent(new URL(req.url,'http://localhost').pathname);
    let file = resolve(root,'.'+pathname);
    if (file !== root && !file.startsWith(root+sep)) throw Error('ruta inválida');
    if ((await stat(file)).isDirectory()) file=join(file,'index.html');
    const ext=file.slice(file.lastIndexOf('.'));
    res.writeHead(200,{'Content-Type':types[ext]||'application/octet-stream'});
    res.end(await readFile(file));
  } catch {res.statusCode=404;res.end('No encontrado');}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const base='http://127.0.0.1:'+server.address().port;
let browser;
const errors=[];
const titles=new Set(), descriptions=new Set();
try {
  browser=await chromium.launch();
  for (const route of routes) {
    const context=await browser.newContext({viewport:{width:1280,height:900}});
    const page=await context.newPage();
    try {
      // No enviar tráfico a terceros ni abrir enlaces de WhatsApp.
      await context.route('**/*',r=>r.request().url().startsWith(base+'/')?r.continue():r.abort());
      const response=await page.goto(base+route);
      assert.equal(response.status(),200);
      assert.equal(await page.locator('h1').count(),1);
      assert.equal(await page.locator('html').getAttribute('lang'),'es-MX');
      const title=await page.title();
      const desc=await page.locator('meta[name="description"]').getAttribute('content');
      assert.ok(title && desc);
      assert.ok(title.length <= 62, `Título excede 62 caracteres en ${route}: ${title.length}`);
      assert.ok(desc.length >= 120 && desc.length <= 158, `Descripción fuera de 120-158 caracteres en ${route}: ${desc.length}`);
      assert.ok(!titles.has(title),'Título duplicado'); titles.add(title);
      assert.ok(!descriptions.has(desc),'Descripción duplicada'); descriptions.add(desc);
      assert.equal(await page.locator('link[rel="canonical"]').getAttribute('href'),origin+route);
      assert.ok(!(await page.locator('meta[name="robots"]').getAttribute('content')).includes('noindex'));
      assert.equal(await page.locator('main#contenido-principal').count(),1);
      const structured=await page.locator('script[type="application/ld+json"]').allTextContents();
      const nodes=structured.flatMap(s=>JSON.parse(s)['@graph']||[]);
      if (route === '/') {
        const businessNode = nodes.find(n => Array.isArray(n['@type']) ? n['@type'].includes('LocalBusiness') : n['@type'] === 'LocalBusiness');
        assert.ok(businessNode, 'Falta nodo LocalBusiness en /');
        const expectedMapUrl = 'https://www.google.com/maps/search/?api=1&query=Novotec%20Hermosillo&query_place_id=ChIJjRezps2EzoYRCoPJhq-C_tA';
        assert.equal(businessNode.hasMap, expectedMapUrl, 'hasMap no apunta a la ficha oficial');
        assert.ok(businessNode.sameAs.includes(expectedMapUrl), 'Falta ficha oficial en LocalBusiness.sameAs');
        const mapLink = page.locator('#contacto a[href="'+expectedMapUrl+'"]');
        assert.equal(await mapLink.count(), 1, 'El enlace de contacto debe apuntar a la ficha oficial');
        assert.equal(await mapLink.getAttribute('aria-label'), 'Ver ficha de Novotec en Google Maps (abre en nueva pestaña)');
        const areas = Array.isArray(businessNode.areaServed) ? businessNode.areaServed : [businessNode.areaServed];
        const areaNames = areas.filter(Boolean).map(a => a.name);
        assert.ok(areaNames.includes('Hermosillo') && areaNames.includes('Sonora'), 'LocalBusiness.areaServed incompleto');
        assert.ok(!areaNames.includes('México') && !areaNames.includes('América Latina'), 'LocalBusiness.areaServed no debe declarar cobertura nacional/LATAM');
        assert.ok(await page.locator('main a[href="tel:+526625085372"]').count() >= 1, 'Falta enlace telefónico en Hero /');
        for (const diagSlug of ['optimizacion-de-computadoras', 'reparacion-de-laptops', 'eliminacion-de-virus', 'recuperacion-de-datos']) {
          assert.ok(await page.locator(`#diagnostico .workbench-panel a[href="/${diagSlug}/"]`).count() >= 1, 'Falta enlace interno en Mesa de Diagnóstico hacia ' + diagSlug);
        }
        assert.ok(await page.locator('#panel-software a[href^="https://wa.me/526861239845"]').count() === 1, 'Canal aislado 526861239845 alterado en panel software');
        assert.equal(await page.locator('.hero-quick-services').count(), 1, 'Falta .hero-quick-services en /');
        const diagHtml = await page.locator('#diagnostico').innerHTML();
        assert.ok(!/24\s*a\s*48\s*horas/i.test(diagHtml) && !/\b24\s*horas\b/i.test(diagHtml), 'Plazos fijos residuales detectados en #diagnostico');
      }
      if (route !== '/' && route !== '/nvda-expert/') {
        assert.equal(await page.locator('.service-trust-strip').count(), 1, 'Falta .service-trust-strip en ' + route);
        const svcNode = nodes.find(n=>n['@type']==='Service'&&n.url===origin+route);
        assert.ok(svcNode, 'Falta nodo Service para ' + route);
        const svcAreas = (Array.isArray(svcNode.areaServed) ? svcNode.areaServed : [svcNode.areaServed]).filter(Boolean).map(a => a.name);
        if (route === '/soporte-tecnico-remoto/') {
          assert.ok(svcAreas.includes('México') && svcAreas.includes('América Latina'), 'Falta cobertura LATAM en remoto');
        } else {
          assert.ok(svcAreas.includes('Hermosillo') && svcAreas.includes('Sonora'), 'Falta cobertura Hermosillo/Sonora en ruta local: ' + route);
          assert.ok(!svcAreas.includes('México') && !svcAreas.includes('América Latina'), 'Ruta local no debe incluir LATAM: ' + route);
        }
        assert.ok(await page.locator('main a[href^="https://wa.me/526625085372"]').count() >= 1);
        assert.ok(await page.locator('main a[href="tel:+526625085372"]').count() >= 1, 'Falta enlace telefónico');
      }
      if (route === '/nvda-expert/') {
        const nvdaSvc = nodes.find(n => n['@type'] === 'Service' && n.url === origin + route);
        assert.ok(nvdaSvc, 'Falta nodo Service en /nvda-expert/');
        const nvdaAreas = (Array.isArray(nvdaSvc.areaServed) ? nvdaSvc.areaServed : [nvdaSvc.areaServed]).filter(Boolean).map(a => a.name);
        assert.ok(nvdaAreas.includes('Hermosillo') && nvdaAreas.includes('México') && nvdaAreas.includes('América Latina'), 'areaServed incompleto en /nvda-expert/');
        const nvdaFaq = nodes.find(n => n['@type'] === 'FAQPage');
        assert.ok(nvdaFaq && Array.isArray(nvdaFaq.mainEntity) && nvdaFaq.mainEntity.length === 4, 'Falta FAQPage con 4 preguntas en /nvda-expert/');
        assert.ok(await page.locator('main a[href^="https://wa.me/526625085372"]').count() >= 1, 'Falta WhatsApp en /nvda-expert/');
        assert.ok(await page.locator('main a[href="tel:+526625085372"]').count() >= 1, 'Falta tel: en /nvda-expert/');
      }
      if (route==='/') for (const slug of slugs) assert.ok(await page.locator('a[href="/'+slug+'/"]').count(),'Sin enlace a '+slug);
      await page.keyboard.press('Tab');
      assert.equal(await page.evaluate(()=>document.activeElement?.getAttribute('href')),'#contenido-principal');
      await page.keyboard.press('Enter');
      assert.equal(await page.evaluate(()=>document.activeElement?.id),'contenido-principal','Salto al contenido');
      const axe=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze();
      if(axe.violations.length) errors.push(route+' axe: '+JSON.stringify(axe.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary,checks:[...n.any,...n.all,...n.none].map(x=>({id:x.id,data:x.data}))}))}))));
      if (route === '/') {
        const tabs = page.locator('.symptom-card[role="tab"]');
        const total = await tabs.count();
        assert.ok(total > 1, 'Mesa de Diagnóstico sin pestañas');
        await tabs.first().focus();
        await page.keyboard.press('Home');
        for (let i=0; i<total; i++) {
          if (i>0) await page.keyboard.press('ArrowRight');
          const tab = tabs.nth(i);
          const panelId = await tab.getAttribute('aria-controls');
          assert.ok(panelId);
          assert.equal(await tab.getAttribute('aria-selected'), 'true');
          assert.equal(await page.evaluate(()=>document.activeElement?.getAttribute('aria-controls')),panelId);
          assert.equal(await page.locator('.symptom-card[aria-selected="true"]').count(),1);
          assert.equal(await page.locator('.workbench-panel:not([hidden])').count(),1);
          const panel = page.locator('#'+panelId);
          assert.ok(await panel.isVisible());
          assert.equal(await panel.evaluate(el=>getComputedStyle(el).opacity),'1','El panel debe conservar contraste durante la transición');
          const panelAudit = await new AxeBuilder({page}).include('#'+panelId).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze();
          if (panelAudit.violations.length) errors.push(panelId+' axe: '+JSON.stringify(panelAudit.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary,checks:[...n.any,...n.all,...n.none].map(x=>({id:x.id,data:x.data}))}))}))));
          console.log('Mesa de Diagnóstico: '+panelId);
        }
        await page.keyboard.press('ArrowRight');
        assert.equal(await tabs.first().getAttribute('aria-selected'),'true');
        await page.keyboard.press('End');
        assert.equal(await tabs.last().getAttribute('aria-selected'),'true');
        await page.keyboard.press('Home');
        assert.equal(await tabs.first().getAttribute('aria-selected'),'true');
      }
      await page.setViewportSize({width:390,height:844});
      await page.reload();
      const toggle=page.locator('#navToggle');
      await toggle.focus();
      await page.keyboard.press('Enter');
      assert.equal(await toggle.getAttribute('aria-expanded'),'true');
      await page.keyboard.press('Escape');
      assert.equal(await toggle.getAttribute('aria-expanded'),'false');
      assert.equal(await page.evaluate(()=>document.activeElement?.id),'navToggle');
      if (route !== '/' && route !== '/nvda-expert/') {
        const mobileRelLinks = page.locator('.related-nav a, .service-cross-links a');
        const relCount = await mobileRelLinks.count();
        assert.ok(relCount > 0, 'Sin enlaces relacionados en ' + route);
        for (let i = 0; i < relCount; i++) {
          const lnk = mobileRelLinks.nth(i);
          if (await lnk.isVisible()) {
            await lnk.scrollIntoViewIfNeeded();
            const box = await lnk.boundingBox();
            assert.ok(box && box.height >= 44, `Enlace móvil menor a 44px en ${route}: ${box?.height}px`);
          }
        }
      }
      if (route === '/') {
        const infoLinks = page.locator('#contacto .info-link');
        const infoCount = await infoLinks.count();
        assert.ok(infoCount > 0, 'Sin .info-link en #contacto');
        for (let i = 0; i < infoCount; i++) {
          const il = infoLinks.nth(i);
          if (await il.isVisible()) {
            await il.scrollIntoViewIfNeeded();
            const ibox = await il.boundingBox();
            assert.ok(ibox && ibox.height >= 44, `.info-link menor a 44px: ${ibox?.height}px`);
          }
        }
        assert.equal(await page.locator('#email').getAttribute('required'), null, '#email debe ser opcional');
        assert.equal(await page.locator('#email').getAttribute('aria-required'), null, '#email no debe tener aria-required');
        assert.equal(await page.locator('#contactForm .form-error[role="alert"]').count(), 0, 'Ningún .form-error debe tener role="alert"');

        // 1) Envío vacío: anuncio único consolidado y foco al primer campo inválido
        await page.locator('#submitBtn').scrollIntoViewIfNeeded();
        await page.locator('#submitBtn').click();
        assert.equal(await page.locator('#contactForm .form-error[role="alert"]').count(), 0);
        assert.equal(await page.locator('#nombre').getAttribute('aria-invalid'), 'true');
        assert.equal(await page.evaluate(() => document.activeElement?.id), 'nombre');
        const errStatusText = await page.locator('#formStatus').textContent();
        assert.match(errStatusText || '', /Hay \d+ campos por revisar en el formulario/i);
        const errFormAxe = await new AxeBuilder({page}).include('#contacto').withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze();
        if (errFormAxe.violations.length) errors.push('/#contacto(error) axe: '+JSON.stringify(errFormAxe.violations.map(v=>({id:v.id,impact:v.impact}))));

        // 2) Envío válido sin llenar #email (simulando bloqueo móvil de window.open)
        await page.evaluate(() => {
          window.__lastWaUrl = null;
          window.open = (url) => { window.__lastWaUrl = url; return null; };
        });
        await page.locator('#nombre').fill('Cliente Prueba Hermosillo');
        await page.locator('#email').fill('');
        await page.locator('#telefono').fill('6625085372');
        await page.locator('#servicio').selectOption('Reparación de laptops');
        await page.locator('#mensaje').fill('Mi laptop no enciende al conectar el cargador.');
        await page.locator('#terminos').check();
        await page.locator('#submitBtn').click();

        assert.equal(await page.locator('#contactForm .has-error').count(), 0, 'No debe haber errores de validación sin #email');
        assert.equal(await page.locator('#contactForm [aria-invalid="true"]').count(), 0);
        assert.equal(await page.evaluate(() => document.activeElement?.id), 'formStatus', '#formStatus debe recibir el foco tras envío válido');
        const waFallback = page.locator('#formStatus #waFallbackLink');
        assert.equal(await waFallback.count(), 1, 'Falta waFallbackLink en #formStatus');
        assert.equal(await waFallback.getAttribute('data-no-wa-track'), '1');
        await waFallback.scrollIntoViewIfNeeded();
        const waBox = await waFallback.boundingBox();
        assert.ok(waBox && waBox.height >= 44, `waFallbackLink menor a 44px: ${waBox?.height}px`);
        const openedWa = await page.evaluate(() => window.__lastWaUrl);
        assert.ok(typeof openedWa === 'string' && openedWa.startsWith('https://wa.me/526625085372?text='), 'URL de WhatsApp inválida');
        const okFormAxe = await new AxeBuilder({page}).include('#contacto').withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze();
        if (okFormAxe.violations.length) errors.push('/#contacto(success) axe: '+JSON.stringify(okFormAxe.violations.map(v=>({id:v.id,impact:v.impact}))));
      }
      console.log('Verificación de estructura, SEO y teclado: '+route);
    } catch(e) { errors.push(route+': '+e.stack); }
    finally {await context.close();}
  }
} finally { if(browser) await browser.close(); await new Promise(r=>server.close(r)); }
if(errors.length) { console.error(errors.join('\n\n')); process.exitCode=1; }
else console.log('Todas las comprobaciones automáticas aprobadas: '+routes.length+' páginas. No equivale a una prueba real de NVDA o TalkBack.');
