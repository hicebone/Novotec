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
      if (route !== '/' && route !== '/nvda-expert/') {
        assert.ok(nodes.some(n=>n['@type']==='Service'&&n.url===origin+route));
        assert.ok(await page.locator('main a[href^="https://wa.me/526625085372"]').count());
        assert.ok(await page.locator('main a[href="tel:+526625085372"]').count() >= 1, 'Falta enlace telefónico');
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
