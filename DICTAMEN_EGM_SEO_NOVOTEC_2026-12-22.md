# Dictamen EGM — SEO, Conversión Comercial y Accesibilidad de Novotec Hermosillo

**Proyecto:** Novotec Hermosillo (`https://novotec.mx/`)  
**Repositorio:** `hicebone/Novotec`  
**Fecha base:** 22 de diciembre de 2026  
**Metodología:** EGM (Elephant Goldfish Method)  
**Rama aislada de trabajo:** `feat/egm-seo-comercial-20261222` (basada en `origin/main`, commit `f968c73`, 20 de diciembre de 2026)  
**Estado de despliegue:** Sin `push` a `main`, sin fusión de PRs, sin cambios en producción, DNS, Google Search Console ni servidor Contabo.

---

## 1. Diagnóstico Elephant (Contexto e Inspección Integral)

### 1.1 Estado del repositorio, ramas, PRs y workflows

- **Desfase local detectado antes de editar:** El repositorio local en `C:\Users\elnov\Documents\Novotec` se encontraba en la rama `feat/fase4-optimizacion-seo-conversion` (`d4dc71c`), y el `main` local apuntaba a `fd4a21b` (PR #11). Tras ejecutar `git fetch origin`, se confirmó que `origin/main` avanzó hasta **`f968c73`** (20 de diciembre de 2026, `SEO: reforzar reparación de laptops y certificación NVDA 2025 (#19)`). Por seguridad e integridad, la rama nueva `feat/egm-seo-comercial-20261222` se creó directamente desde `origin/main` (`f968c73`).
- **Pull requests abiertos en GitHub (consultados vía API pública el 22 de diciembre de 2026):**
  - PR #18: `Fase 6: prototipo aislado para prospectos, cotizaciones e ingresos` (`feat/fase6-registro-comercial-prototipo-20261219` → `main`, actualizado 19 dic 2026). No se tocó ni fusionó.
  - PR #5: `Preparar saludo de Santa con audio natural y accesible` (`feature/navidad-audio-natural` → `main`, actualizado 12 dic 2026). No se tocó ni fusionó.
- **Últimos commits en `origin/main`:**
  - `f968c73` (20 dic 2026): PR #19 — reforzar intención bilingüe en reparación de laptops y H1 de NVDA Certified Expert 2025.
  - `63f599b` (19 dic 2026): PR #16 — alinear title y description con oferta Windows `$299` MXN.
  - `96a285d` (19 dic 2026): PR #15 — aclarar promoción de optimización Windows `$299` MXN y alcance.
  - `f571a8b` (18 dic 2026): Fase 5 — enlazar ficha oficial de Google Maps (`Place ID: ChIJjRezps2EzoYRCoPJhq-C_tA`) y `hasMap` / `sameAs` en `SchemaOrg.astro`.
  - `21ec538` (18 dic 2026): nuevo logotipo Novotec 2026.
  - `7b68d6c` (18 dic 2026): Fase 4 — SEO comercial y accesibilidad verificada.
- **Workflows de GitHub Actions:**
  - `.github/workflows/deploy.yml`: despliega a GitHub Pages únicamente en `push` a `main` o `workflow_dispatch`. Última ejecución en `main`: `completed / success` (20 dic 2026, 15:48Z+).
  - `.github/workflows/seo-validation.yml`: ejecuta `npm run check`, `npm run build`, `node scripts/audit-seo.mjs` (Playwright + `@axe-core/playwright`) y `npm audit --audit-level=moderate` en PRs hacia `main`.

### 1.2 Comparación entre código fuente (`origin/main`) y las 10 páginas públicas desplegadas

Se verificaron las 10 URLs reales incluidas en `https://novotec.mx/sitemap-0.xml` (referenciado por `https://novotec.mx/sitemap-index.xml` y `https://novotec.mx/robots.txt`).

**Hallazgo de nomenclatura de ruta importante:** La URL `https://novotec.mx/optimizacion-y-ssd/` devuelve **HTTP 404** porque no existe en el repositorio ni en el sitemap. La ruta canónica real publicada es `https://novotec.mx/optimizacion-de-computadoras/` (**HTTP 200**).

Resumen de las 10 páginas en vivo antes de los cambios de esta rama:

| URL | HTTP | Title (long.) | Meta description (long.) | Canonical | Robots | H1 | WA / Tel |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- | :---: |
| `/` | 200 | `Novotec Hermosillo \| Soporte Técnico, Laptops, PC y NVDA` (56) | `Soporte técnico y reparación de laptops y computadoras en Hermosillo y Sonora, SSD y rescate de archivos. Soporte remoto y NVDA en México y LATAM.` (146) | `https://novotec.mx/` | `index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1` | `Novotec Hermosillo: soporte técnico en cómputo y asistencia remota NVDA` | 23 / 5 |
| `/reparacion-de-laptops/` | 200 | `Reparación de Laptops en Hermosillo y Sonora \| Novotec` (54) | `¿Tu laptop no enciende, se calienta, da pantalla azul o rompió bisagras? Diagnóstico por componente en Hermosillo y cotización por WhatsApp o llamada.` (150) | `https://novotec.mx/reparacion-de-laptops/` | `index, follow, ...` | `Reparación de laptops en Hermosillo` | 7 / 5 |
| `/reparacion-de-computadoras/` | 200 | `Reparación y Soporte de Computadoras en Hermosillo \| Novotec` (60) | `Servicio técnico y reparación de computadoras en Hermosillo y Sonora: atención a domicilio o con cita para fallas de encendido, pantalla azul y mantenimiento.` (158) | `https://novotec.mx/reparacion-de-computadoras/` | `index, follow, ...` | `Reparación y servicio técnico de computadoras en Hermosillo` | 7 / 5 |
| `/optimizacion-de-computadoras/` | 200 | `Optimización Windows y SSD en Hermosillo \| Novotec` (50) | `Optimización de Windows 10 y 11 por $299 MXN en Hermosillo. Mejoramos inicio y configuración según tu equipo. SSD y RAM se cotizan aparte. Escríbenos.` (150) | `https://novotec.mx/optimizacion-de-computadoras/` | `index, follow, ...` | `Instalación de SSD y optimización de computadoras lentas en Hermosillo` | 7 / 5 |
| `/instalacion-de-windows/` | 200 | `Formateo e Instalación de Windows en Hermosillo \| Novotec` (57) | `Formateo e instalación de Windows en Hermosillo sin borrar tus archivos: respaldo previo verificado, drivers oficiales y equipo listo para trabajar.` (148) | `https://novotec.mx/instalacion-de-windows/` | `index, follow, ...` | `Formateo e Instalación de Windows en Hermosillo` | 7 / 5 |
| `/eliminacion-de-virus/` | 200 | `Eliminación de Virus y Malware en Hermosillo \| Novotec` (54) | `¿Ventanas emergentes, navegador alterado o USB con accesos directos? Eliminación de virus en Hermosillo protegiendo tus documentos. Cotiza por WhatsApp.` (152) | `https://novotec.mx/eliminacion-de-virus/` | `index, follow, ...` | `Eliminación de virus y limpieza de malware en Hermosillo` | 7 / 5 |
| `/recuperacion-de-datos/` | 200 | `Recuperación de Datos y Archivos en Hermosillo \| Novotec` (56) | `¿Necesitas recuperar archivos de disco duro, SSD o USB en Hermosillo? Evaluación lógica sin formatear el medio original y trato confidencial. Consulta hoy.` (155) | `https://novotec.mx/recuperacion-de-datos/` | `index, follow, ...` | `Recuperación de datos y rescate de archivos en Hermosillo` | 7 / 5 |
| `/soporte-tecnico-remoto/` | 200 | `Soporte Técnico Remoto en México y LATAM \| Novotec` (50) | `¿Soporte técnico remoto en español? Resolvemos errores de Windows, impresoras y NVDA desde Hermosillo para México y Latinoamérica por sesión supervisada.` (153) | `https://novotec.mx/soporte-tecnico-remoto/` | `index, follow, ...` | `Soporte técnico remoto en español para México y Latinoamérica` | 7 / 5 |
| `/redes-wifi/` | 200 | `Redes Wi-Fi e Impresoras en Hermosillo \| Novotec` (48) | `Configuración y soporte de redes Wi-Fi a domicilio en Hermosillo: zonas sin señal, routers, repetidores e impresoras compartidas en casa u oficina.` (147) | `https://novotec.mx/redes-wifi/` | `index, follow, ...` | `Configuración y soporte de redes Wi-Fi en Hermosillo` | 7 / 5 |
| `/nvda-expert/` | 200 | `Soporte y Capacitación NVDA en México y LATAM \| Novotec` (55) | `Soporte y capacitación en NVDA en español con experto certificado 2025 (n.º 00917) y 25+ años de experiencia. Presencial en Hermosillo y remoto México/LATAM.` (157) | `https://novotec.mx/nvda-expert/` | `index, follow, ...` | `Soporte y capacitación NVDA en español \| NVDA Certified Expert 2025` | 7 / 6 |

**Conclusión de paridad:** Las 10 páginas desplegadas coinciden con `origin/main` (`f968c73`, última modificación en headers HTTP: `Sun, 20 Dec 2026 15:49:25 GMT`). Todos los títulos (48–60 caracteres), descripciones (146–158 caracteres), etiquetas H1 y URLs canónicas son únicos y consistentes.

### 1.3 Revisión de keywords y canibalización entre servicios

- Cada página atiende una intención de búsqueda diferenciada y complementaria:
  - `/reparacion-de-laptops/`: hardware portátil (no enciende, pantalla, bisagras, calor, batería, pantalla azul).
  - `/reparacion-de-computadoras/`: PC de escritorio, oficina, gamer, fuente de poder, gabinete, atención a domicilio en Hermosillo.
  - `/optimizacion-de-computadoras/`: lentitud, disco al 100%, migración a SSD/RAM y promoción de optimización de Windows 10/11 por `$299` MXN.
  - `/instalacion-de-windows/`: formateo limpio con respaldo verificado y drivers oficiales.
  - `/eliminacion-de-virus/`: adware, ventanas emergentes, USB con accesos directos.
  - `/recuperacion-de-datos/`: rescate lógico no destructivo de HDD/SSD/USB.
  - `/soporte-tecnico-remoto/`: sesión remota supervisada en español para México y Latinoamérica (MST / UTC-7).
  - `/redes-wifi/`: cobertura inalámbrica, routers, repetidores e impresoras compartidas en Hermosillo.
  - `/nvda-expert/`: acreditación individual NVDA Certified Expert 2025 (`00917`), capacitación y pruebas reales con NVDA.
- **No se detecta canibalización grave.** La única superposición menor es la mención de "pantalla azul" entre laptops, PC y Windows, pero cada página la enmarca en su contexto exacto (diagnóstico de hardware portátil vs gabinete/fuente vs reinstalación limpia).
- **Diferenciación territorial verificada:** En `SchemaOrg.astro`, `LocalBusiness` y los 7 servicios físicos declaran exclusivamente `Hermosillo` y `Sonora`. Solo `/soporte-tecnico-remoto/` y `/nvda-expert/` declaran cobertura remota en `México` y `América Latina`, aclarando en texto que el trabajo físico se limita a Hermosillo y Sonora.

### 1.4 Verificación específica de `/instalacion-de-windows/` (estado `PENDING_GSC`)

Resultados comprobados en vivo el 22 de diciembre de 2026:

- `https://novotec.mx/instalacion-de-windows/` → **HTTP 200 OK**, `Content-Length: 49493`, `Last-Modified: Sun, 20 Dec 2026 15:49:25 GMT`, sin bloqueo de caché ni errores.
- `https://novotec.mx/instalacion-de-windows` (sin barra final) → **HTTP 301 Moved Permanently** → `Location: https://novotec.mx/instalacion-de-windows/`.
- `http://novotec.mx/instalacion-de-windows/` → **HTTP 301 Moved Permanently** → `Location: https://novotec.mx/instalacion-de-windows/`.
- `https://www.novotec.mx/instalacion-de-windows/` → **HTTP 301 Moved Permanently** → `Location: https://novotec.mx/instalacion-de-windows/`.
- Meta robots: `index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1`.
- Canonical: `<link rel="canonical" href="https://novotec.mx/instalacion-de-windows/" />` (coincide con la URL exacta del sitemap).
- Sitemap: presente en `https://novotec.mx/sitemap-0.xml` como `<loc>https://novotec.mx/instalacion-de-windows/</loc>`.
- `robots.txt`: `Allow: /` y `Sitemap: https://novotec.mx/sitemap-index.xml`.

**Dictamen sobre indexación:** No existe ningún bloqueo técnico, error HTTP, redirección en bucle ni directiva `noindex` en `/instalacion-de-windows/`. La etiqueta `PENDING_GSC` del informe del 22 de diciembre corresponde a una ausencia temporal de consulta/actualización en Search Console, **no** a una desindexación confirmada. Se requiere confirmar manualmente en Google Search Console (Inspección de URLs) únicamente si el estado persiste en los próximos días.

### 1.5 Integridad de `/nvda-expert/`

- Se comprobó el contenido de `src/pages/nvda-expert.astro` y el archivo oficial del certificado:
  - Archivo público: `https://novotec.mx/certificados/certificado-nvda-expert-gerardo-hiram-novoa-blanco-00917.pdf` → **HTTP 200**, `Content-Type: application/pdf`, `Content-Length: 268917` bytes (idéntico al archivo local en `public/certificados/`).
  - Titular, certificado (`00917`), organismo (`NV Access, Australia`), enlace al directorio oficial, fecha de registro (`25 de noviembre de 2026`), transparencia sobre alcance (sin atribuir certificaciones WCAG ni IAAP), 4 FAQs con `FAQPage` y `Service` en Schema.org se mantienen intactos.
  - **No se modificó `/nvda-expert/`** para preservar su integridad editorial y técnica.

### 1.6 Telemetría y servidor Contabo (`stats.novotec.mx`)

- `https://stats.novotec.mx/` responde **HTTP 401 Unauthorized** (panel privado protegido por autenticación; no se alteró base de datos, credenciales ni configuración de Contabo).
- Auditoría del script de telemetría en `src/layouts/Layout.astro`:
  - Endpoint: `https://stats.novotec.mx/api/event` vía `navigator.sendBeacon` (fallback `fetch` con `credentials: 'omit'` y `keepalive: true`).
  - Eventos registrados: `page_view`, `diagnostic_tab_select`, `whatsapp_click`, `phone_click`, `form_start`, `form_submit`.
  - Protección de exclusiones: `isLocalOrAutomation()` bloquea `navigator.webdriver`, `file:`, `localhost`, `127.0.0.1`, `[::1]` y `hicebone.github.io`; `isInternalTestTraffic()` soporta `?novotec_test=1|0` con `traffic_class: 'internal_test'`.
  - Deduplicación por `sessionStorage` (`novotec_ev_dedup_v1`): cooldowns de 5 s (`page_view`, `whatsapp_click`, `phone_click`), 15 s (`diagnostic_tab_select`), 30 s (`form_start`) y 10 s (`form_submit`).
  - Diferenciación comercial: los eventos miden **intenciones de contacto** (clic en WhatsApp/teléfono o envío del formulario que abre WhatsApp), no clientes confirmados ni ventas cerradas.
  - **Defecto real localizado (P2):** el enlace de respaldo `waFallbackLink` generado dinámicamente tras enviar `#contactForm` no excluía el listener global de `wa.me/`, permitiendo registrar un evento `whatsapp_click` adicional además del `form_submit` en la misma solicitud. Corregido en esta rama con `data-no-wa-track="1"`.

### 1.7 Interpretación de la línea base histórica de Google Search Console

Los datos base proporcionados (277 impresiones en 28 días, 3 clics, CTR 1.08%, posición media 8.06, 70 impresiones en laptops, 32 en computadoras, 2 intenciones semanales de WhatsApp) se tratan estrictamente como **línea base histórica previa**. Dado que los despliegues clave de Fases 4, 5 y PRs #15, #16 y #19 ocurrieron entre el **18 y 20 de diciembre de 2026**, Google aún está procesando y consolidando esos cambios. No es técnicamente válido concluir hoy un fallo SEO ni una caída por métricas todavía en ventana de maduración.

---

## 2. Dictamen Independiente Goldfish (Hallazgos Clasificados P0–P3)

| Severidad | ID | Hallazgo verificado con evidencia | Estado en esta rama |
| :---: | :--- | :--- | :--- |
| **P0** | GF-01 | **`Navidad.astro` reproduce voz automática sin gesto de usuario (`setTimeout(..., 3500)` + `window.speechSynthesis.cancel()`).** Activo entre el 12 y 26 de diciembre de 2026 (hoy 22 de diciembre). Interfiere directamente con la síntesis de NVDA y TalkBack, incumple control de audio (WCAG 1.4.2), coloca el botón `#navidad-sonido` fuera de un landmark semántico y lo remueve a los 25 s incluso si conserva el foco del teclado. | **Corregido** en `src/components/Navidad.astro` + aserción añadida en `scripts/audit-seo.mjs`. |
| **P0** | GF-02 | **Fricción comercial en la portada (`Hero.astro`).** Las 3 líneas de mayor intención local (`reparacion-de-laptops`, `reparacion-de-computadoras`, `optimizacion-de-computadoras`) no tenían accesos directos arriba del pliegue dentro del Hero, obligando a desplazarse hasta la Mesa de Diagnóstico o la cuadrícula de servicios. | **Corregido** con `<nav aria-label="Servicios más solicitados en Hermosillo">` y 3 enlaces accesibles con foco visible y `min-height: 44px` en móvil. |
| **P0** | GF-03 | **Oportunidad comercial concreta en `/reparacion-de-laptops/` y plantilla de servicios (`[servicio].astro`).** La metadescripción y la lista de síntomas de laptops no explicitaban "batería" (alta intención de búsqueda); faltaba una FAQ consolidada de tiempo de diagnóstico y garantía por escrito; y la parte superior de `[servicio].astro` no resumía de un vistazo las 3 certezas clave (presupuesto previo, modalidad de atención y garantía). | **Corregido** en `src/data/localServices.ts` (`id: "laptops"`) y `src/pages/[servicio].astro` (`.service-trust-strip` + `min-height: 44px` móvil para enlaces relacionados). |
| **P1** | GF-04 | **Pendiente validación manual humana con lectores de pantalla reales (NVDA en Windows y TalkBack en Android).** Las pruebas automáticas Playwright/axe-core no sustituyen la revisión real de foco, navegación móvil y anuncios dinámicos. | **Documentado como pendiente obligatorio** previo o posterior al despliegue. |
| **P1** | GF-05 | **Estado `PENDING_GSC` de `/instalacion-de-windows/` y maduración de despliegues del 18–20 dic.** Sin error técnico comprobado; requiere seguimiento en Search Console durante las próximas semanas. | **Monitoreo pendiente** en GSC (no requiere cambios de código). |
| **P2** | GF-06 | **Posible doble conteo `form_submit` + `whatsapp_click` en `ContactForm.astro`.** El enlace de respaldo generado al enviar el formulario disparaba el listener global de `wa.me/`. | **Corregido** con `data-no-wa-track="1"` en `ContactForm.astro` y condición en `Layout.astro`. |
| **P2** | GF-07 | **`BreadcrumbList` en `SchemaOrg.astro` para páginas de servicio incluía `pageTitle` con el sufijo `\| Novotec`.** | **Corregido** usando `schemaServiceName` (o título sin sufijo de marca). |
| **P2** | GF-08 | **Salto de nivel de encabezado en `Footer.astro` (`<h3>` sin `<h2>` contenedor en pie de página).** | **Corregido** cambiando `<h3 class="footer-heading">` a `<h2 class="footer-heading">` sin alterar estilos visuales. |
| **P3** | GF-09 | **PRs antiguos abiertos (#5 y #18) y `main` local desfasado respecto a `origin/main`.** No afectan producción, pero conviene depurar ramas y revisar PR #5/#18 con calma. | **Documentado** (no se modificaron ni fusionaron PRs). |
| **P3** | GF-10 | **Verificación de `stats.novotec.mx` autenticado.** No se accedió al panel interno por requerir credenciales HTTP 401; confirmar desde el panel privado el conteo real de eventos y exclusión de `internal_test`. | **Pendiente de revisión manual** por el propietario. |

---

## 3. Revisión Individual del Resto de los Servicios

1. **Reparación de computadoras (`/reparacion-de-computadoras/`):** HTTP 200, título de 60 caracteres, descripción de 158, distingue PC de escritorio/oficina/gamer y servicio a domicilio en Hermosillo. Recibe automáticamente `.service-trust-strip` y la mejora de breadcrumb estructurado. Sin cambios de copy necesarios.
2. **Optimización y SSD (`/optimizacion-de-computadoras/`):** HTTP 200, título de 50 caracteres, descripción de 150 con promoción existente `$299` MXN claramente acotada (SSD y RAM aparte). Recibe `.service-trust-strip`. Nota: no crear `/optimizacion-y-ssd/` para no duplicar contenido ni fragmentar autoridad.
3. **Instalación de Windows (`/instalacion-de-windows/`):** HTTP 200, redirecciones 301 limpias desde HTTP, `www` y sin barra final, canonical exacta y presente en sitemap. Recibe `.service-trust-strip`.
4. **Eliminación de virus (`/eliminacion-de-virus/`):** HTTP 200, alcance claro (sin formatear cuando es viable, limpieza de USB y enlace cruzado a soporte remoto para casos leves). Recibe `.service-trust-strip`.
5. **Recuperación de datos (`/recuperacion-de-datos/`):** HTTP 200, tono técnico honesto (sin prometer 100% ni cuarto limpio propio, protocolo no destructivo). Recibe `.service-trust-strip`.
6. **Soporte técnico remoto (`/soporte-tecnico-remoto/`):** HTTP 200, alcance remoto en español para México y Latinoamérica (`MST / UTC-7`, sesión única supervisada), correctamente diferenciado en Schema.org. Recibe `.service-trust-strip` con variante remota (`Sesión remota supervisada (MST / UTC-7)`).
7. **Redes Wi-Fi (`/redes-wifi/`):** HTTP 200, enfoque a domicilio en Hermosillo para señal, routers e impresoras compartidas. Recibe `.service-trust-strip`.
8. **NVDA Expert (`/nvda-expert/`):** HTTP 200, certificado PDF `00917` accesible (`268917` bytes), acreditación individual NVDA Certified Expert 2025 intacta y sin atribuir certificaciones externas. No modificada.

---

## 4. Resultados de Compilación, Pruebas y Evidencia de Accesibilidad

### 4.1 Compilación y verificación estática (ejecutadas el 22 de diciembre de 2026)

- **`npm run check` (`astro check`):** `Result (27 files): 0 errors, 0 warnings, 0 hints`.
- **`npm run build` (`astro build`):** `11 page(s) built in 931ms` (incluyendo las 10 páginas públicas + `/404.html` + `sitemap-index.xml`).
- **Archivos modificados:** 9 archivos exactos (`scripts/audit-seo.mjs`, `src/components/ContactForm.astro`, `src/components/Footer.astro`, `src/components/Hero.astro`, `src/components/Navidad.astro`, `src/components/SchemaOrg.astro`, `src/data/localServices.ts`, `src/layouts/Layout.astro`, `src/pages/[servicio].astro`). `package.json` y `package-lock.json` sin cambios.

### 4.2 Auditoría automatizada SEO, Schema.org, teclado y WCAG 2.2 AA (`node scripts/audit-seo.mjs`)

- **Resultado:** `Todas las comprobaciones automáticas aprobadas: 10 páginas. No equivale a una prueba real de NVDA o TalkBack.`
- **Verificaciones ejecutadas en Playwright + `@axe-core/playwright` (`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`):**
  - HTTP 200, exactamente un `<h1>`, `lang="es-MX"`, títulos y metadescripciones únicos, canonical exacta, ausencia de `noindex`, `main#contenido-principal`.
  - Schema.org `LocalBusiness`, `hasMap` / `sameAs` hacia Google Maps, `areaServed` correcto (Hermosillo/Sonora para físicos; México/LATAM para remoto y NVDA), `FAQPage` en `/nvda-expert/`.
  - Preservación del canal aislado `526861239845` en el panel de software de la Mesa de Diagnóstico.
  - Enlaces telefónicos `tel:+526625085372` y WhatsApp `wa.me/526625085372` presentes en las páginas auditadas.
  - Navegación por teclado en SkipLink (`Tab` + `Enter` → `#contenido-principal`), 6 pestañas de la Mesa de Diagnóstico (`Home`, `ArrowRight`, `End`) con verificación axe-core por panel y opacidad `1`, y menú móvil (`390x844`, `Enter` expande, `Escape` cierra y devuelve foco a `#navToggle`).
  - Nuevas aserciones EGM aprobadas: presencia de los 3 accesos rápidos en `Hero.astro`, presencia de `.service-trust-strip` en las 8 rutas de servicio, mención de batería y pantalla en la metadescripción de `/reparacion-de-laptops/`, y ausencia de auto-reproducción de `speak()` vía `setTimeout` en `Navidad.astro`.

### 4.3 Pruebas manuales NO ejecutadas (no se dan por aprobadas)

- Navegación y anuncio real con **NVDA en Windows** (incluyendo lectura de `.service-trust-strip`, `Hero.astro` accesos rápidos y el `<aside>` de saludo navideño bajo interacción manual).
- Navegación y gestos táctiles reales con **TalkBack en Android** en viewport móvil.
- Verificación manual del panel autenticado `stats.novotec.mx` y de la Inspección de URLs en Google Search Console para `/instalacion-de-windows/`.

---

## 5. Evaluación de Impacto SEO y Comercial

### Mejoras técnicas verificadas hoy (inmediatas tras un eventual despliegue)

- Eliminación del riesgo crítico de interferencia de audio automático con NVDA y TalkBack durante la campaña navideña (12–26 dic 2026).
- Reducción de pasos para acceder desde la portada a las 3 líneas comerciales prioritarias (laptops, computadoras y optimización/SSD).
- Cobertura más precisa de la intención de búsqueda de laptops (encendido, pantalla, batería, calor y pantalla azul) con certezas de diagnóstico y garantía visibles antes del primer scroll extenso.
- Datos estructurados de `BreadcrumbList` más limpios y jerarquía de encabezados coherente en el pie de página.
- Telemetría de formulario más limpia al evitar doble conteo `form_submit` + `whatsapp_click` en el enlace de respaldo.

### Resultados SEO y comerciales NO comprobables hoy (medibles en 2 a 8 semanas)

- Evolución de impresiones, clics, CTR y posición media en Google Search Console para `/reparacion-de-laptops/`, `/reparacion-de-computadoras/` y `/optimizacion-de-computadoras/`.
- Consolidación de la indexación de `/instalacion-de-windows/` en Search Console.
- Incremento real de solicitudes auténticas por WhatsApp y llamadas telefónicas en Hermosillo (medido en `stats.novotec.mx` y confirmaciones reales de atención, distinguiendo intención de cliente confirmado).
