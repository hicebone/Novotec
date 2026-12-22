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
      await page.route('**/*',r=>r.request().url().startsWith(base+'/')?r.continue():r.abort());
      const response=await page.goto(base+route);
      assert.equal(response.status(),200);
      assert.equal(await page.locator('h1').count(),1);
      assert.equal(await page.locator('html').getAttribute('lang'),'es-MX');
      const title=await page.title();
      const desc=await page.locator('meta[name="description"]').getAttribute('content');
      assert.ok(title && desc);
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
        const quickNav = page.locator('nav[aria-label="Servicios más solicitados en Hermosillo"]');
        assert.equal(await quickNav.count(), 1, 'Falta navegación de accesos rápidos en Hero /');
        for (const quickSlug of ['reparacion-de-laptops', 'reparacion-de-computadoras', 'optimizacion-de-computadoras']) {
          assert.equal(await quickNav.locator(`a[href="/${quickSlug}/"]`).count(), 1, 'Falta acceso rápido en Hero hacia ' + quickSlug);
        }
        for (const diagSlug of ['optimizacion-de-computadoras', 'reparacion-de-laptops', 'eliminacion-de-virus', 'recuperacion-de-datos']) {
          assert.ok(await page.locator(`#diagnostico .workbench-panel a[href="/${diagSlug}/"]`).count() >= 1, 'Falta enlace interno en Mesa de Diagnóstico hacia ' + diagSlug);
        }
        assert.ok(await page.locator('#panel-software a[href^="https://wa.me/526861239845"]').count() === 1, 'Canal aislado 526861239845 alterado en panel software');
      }
      if (route !== '/' && route !== '/nvda-expert/') {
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
        assert.equal(await page.locator('.service-trust-strip').count(), 1, 'Falta bloque .service-trust-strip en ' + route);
        if (route === '/reparacion-de-laptops/') {
          assert.ok(desc.toLowerCase().includes('batería') && desc.toLowerCase().includes('pantalla'), 'Metadescripción de laptops debe mencionar batería y pantalla');
        }
      }
      const pageHtml = await page.content();
      assert.ok(!/setTimeout\s*\(\s*(?:function\s*\(\)\s*\{[^}]*|\(\)\s*=>\s*\{?[^}]*)speak\s*\(/.test(pageHtml), 'Navidad.astro no debe reproducir síntesis de voz automática mediante setTimeout en ' + route);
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
      console.log('Verificación de estructura, SEO y teclado: '+route);
    } catch(e) { errors.push(route+': '+e.stack); }
    finally {await context.close();}
  }
} finally { if(browser) await browser.close(); await new Promise(r=>server.close(r)); }
if(errors.length) { console.error(errors.join('\n\n')); process.exitCode=1; }
else console.log('Todas las comprobaciones automáticas aprobadas: '+routes.length+' páginas. No equivale a una prueba real de NVDA o TalkBack.');
