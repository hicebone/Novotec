# Plan de Corrección SEO, Comercial y Accesibilidad — Novotec Hermosillo

**Fecha:** 22 de diciembre de 2026  
**Rama aislada:** `feat/egm-seo-comercial-20261222` (desde `origin/main`, commit `f968c73`)  
**Estado:** Cambios implementados y verificados en local en la rama aislada. **Sin `push` a `main`, sin merge y sin despliegue.**  
**Documento relacionado:** `DICTAMEN_EGM_SEO_NOVOTEC_2026-12-22.md`

---

## 1. Plan Priorizado

| Prioridad | Acción | Estado | Dependencia / Nota |
| :---: | :--- | :--- | :--- |
| **P0** | Corregir `src/components/Navidad.astro`: eliminar auto-reproducción de voz (`speechSynthesis`) sin gesto de usuario, envolver el botón en `<aside aria-label="Saludo navideño de temporada">` y evitar eliminar el botón mientras tenga foco de teclado. | Implementado y validado automáticamente | Crítico entre el 12 y 26 de diciembre de 2026 para usuarios de NVDA/TalkBack (WCAG 1.4.2). |
| **P0** | Añadir en `src/components/Hero.astro` un bloque `<nav>` de 3 accesos rápidos hacia `/reparacion-de-laptops/`, `/reparacion-de-computadoras/` y `/optimizacion-de-computadoras/` con alto contraste, foco visible y área táctil de 44 px en móvil. | Implementado y validado automáticamente | Mejora acceso inmediato a las 3 líneas de mayor intención comercial en Hermosillo. |
| **P0** | Optimizar `src/data/localServices.ts` (`id: "laptops"`): afinar metadescripción (150 caracteres incluyendo batería y pantalla), añadir síntoma de batería y FAQ de diagnóstico/garantía con datos ya publicados en el sitio. Añadir `.service-trust-strip` y `min-height: 44px` móvil para enlaces relacionados en `src/pages/[servicio].astro`. | Implementado y validado automáticamente | No inventa precios, reseñas, horarios ni garantías nuevas. |
| **P1** | Realizar pruebas manuales reales con **NVDA en Windows** y **TalkBack en Android** sobre el sitio compilado en `dist/` o vista previa de PR antes de fusionar. | Pendiente de validación humana | No se da por aprobado sin evidencia manual. |
| **P1** | Verificar manualmente en Google Search Console la inspección de URL de `https://novotec.mx/instalacion-de-windows/` y monitorear 2–8 semanas los resultados de los cambios del 18–20 dic y de esta rama. | Pendiente de seguimiento | No hay bloqueo técnico ni `noindex` en vivo. |
| **P2** | Evitar doble conteo `form_submit` + `whatsapp_click` en el enlace de respaldo generado por `ContactForm.astro` mediante atributo `data-no-wa-track="1"` y guarda en `Layout.astro`. | Implementado y validado en build | Sin cambios en `STATS_ENDPOINT`, exclusiones de bots/pruebas ni `COOLDOWN_MS`. |
| **P2** | Limpiar `BreadcrumbList` en `SchemaOrg.astro` para páginas de servicio usando `schemaServiceName` sin el sufijo `\| Novotec`. | Implementado y validado automáticamente | Mejora limpieza semántica de datos estructurados. |
| **P2** | Cambiar `<h3 class="footer-heading">` a `<h2 class="footer-heading">` en `Footer.astro` para evitar saltos de nivel de encabezado. | Implementado y validado automáticamente | Conserva exactamente el mismo estilo visual. |
| **P3** | Revisar posteriormente el panel autenticado `stats.novotec.mx` y decidir qué hacer con los PRs antiguos abiertos (#5 y #18) y la sincronización de la rama local `main`. | Pendiente del propietario | Fuera del alcance de modificación de esta rama. |

---

## 2. Archivos Modificados en la Rama Aislada

9 archivos modificados (`+121 / -14` líneas respecto a `origin/main`):

1. `src/components/Navidad.astro`
2. `src/components/Hero.astro`
3. `src/data/localServices.ts` (únicamente el registro `id: "laptops"`)
4. `src/pages/[servicio].astro`
5. `src/components/ContactForm.astro`
6. `src/layouts/Layout.astro`
7. `src/components/SchemaOrg.astro`
8. `src/components/Footer.astro`
9. `scripts/audit-seo.mjs`

**Archivos protegidos que NO fueron modificados:**

- `src/pages/nvda-expert.astro` y `public/certificados/certificado-nvda-expert-gerardo-hiram-novoa-blanco-00917.pdf`
- `src/data/businessProfile.ts`, `src/data/homeFaqs.ts`, `src/data/nvdaFaqs.ts`
- `package.json`, `package-lock.json`, `astro.config.mjs`, `public/robots.txt`
- Workflows en `.github/workflows/`
- Infraestructura de Contabo, DNS y Google Search Console

---

## 3. Diferencias Propuestas Antes / Después

### 3.1 `src/components/Navidad.astro`
- **Antes:** `<button id="navidad-sonido" ...>` fuera de landmark; `setTimeout(function(){if(!document.hidden)speak()},3500);` activando síntesis de voz automáticamente; `setTimeout(function(){button.remove()},25000);` eliminando el botón sin revisar el foco.
- **Después:** `<aside id="navidad-aviso" aria-label="Saludo navideño de temporada" hidden><button id="navidad-sonido" ...></button></aside>`; **eliminado** el disparo automático de `speak()` (solo suena si la persona pulsa el botón); al cumplir 25 s, solo se retira si `document.activeElement !== button` (en caso contrario espera a `blur`).

### 3.2 `src/components/Hero.astro`
- **Antes:** Tras `.hero-call-wrap`, saltaba directamente a `.hero-guarantees` sin enlaces directos a los 3 servicios principales.
- **Después:** Incluye `<nav class="hero-quick-services" aria-label="Servicios más solicitados en Hermosillo">` con enlaces a `Reparación de laptops`, `Reparación de computadoras` y `Optimización y SSD` (foco visible `:focus-visible`, contraste alto sobre fondo oscuro y `min-height: 44px` en móvil ≤ 600 px).

### 3.3 `src/data/localServices.ts` (`id: "laptops"`)
- **Antes (`description`, 150 car.):** `¿Tu laptop no enciende, se calienta, da pantalla azul o rompió bisagras? Diagnóstico por componente en Hermosillo y cotización por WhatsApp o llamada.`
- **Después (`description`, 150 car.):** `¿Tu laptop no enciende, falla pantalla o batería, se calienta o da pantalla azul? Diagnóstico claro en Hermosillo y cotización por WhatsApp o llamada.`
- **Síntoma agregado:** `Batería que no carga, dura pocos minutos o presenta hinchazón en la carcasa`.
- **FAQ agregada (5.ª pregunta):** `¿Cuánto tarda el diagnóstico de una laptop y ofrecen garantía?` → `El diagnóstico inicial promedio es de 24 a 48 horas. Te entregamos un presupuesto claro por WhatsApp o llamada antes de intervenir o pedir refacciones, y los trabajos realizados cuentan con garantía por escrito conforme al alcance acordado.`

### 3.4 `src/pages/[servicio].astro`
- **Antes:** Debajo del párrafo introductorio de orientación de `.service-actions`, pasaba directamente a `service.intentSection` sin un resumen escaneable de certezas.
- **Después:** Añade `<ul class="service-trust-strip" aria-label="Certezas del servicio">` con 3 puntos basados en datos reales del sitio (`Diagnóstico y presupuesto previo antes de intervenir`, modalidad local o remota según `service.serviceScope`, y `Garantía por escrito conforme al alcance acordado`). En `<= 768px`, aplica `min-height: 44px` a `.related-nav a` y `.service-cross-links a`.

### 3.5 `src/components/ContactForm.astro` y `src/layouts/Layout.astro`
- **Antes:** El enlace de respaldo `waFallbackLink` disparaba el listener global de `wa.me/`, registrando `whatsapp_click` además de `form_submit`.
- **Después:** `waFallbackLink.setAttribute('data-no-wa-track', '1')` y guarda `link.getAttribute('data-no-wa-track') !== '1'` en `Layout.astro`.

### 3.6 `src/components/SchemaOrg.astro`
- **Antes:** `"name": pageTitle` en el paso 2 de `BreadcrumbList` de páginas de servicio (incluía `| Novotec`).
- **Después:** `"name": schemaServiceName || pageTitle.replace(/\s*\|\s*Novotec(?:\s+Expert)?$/, "")`.

### 3.7 `src/components/Footer.astro`
- **Antes:** `<h3 class="footer-heading">Navegación</h3>` y `<h3 class="footer-heading">Horario y Cobertura</h3>`.
- **Después:** `<h2 class="footer-heading">Navegación</h2>` y `<h2 class="footer-heading">Horario y Cobertura</h2>`.

### 3.8 `scripts/audit-seo.mjs`
- Añade 3 comprobaciones puntuales: accesos rápidos en el Hero de `/`, `.service-trust-strip` en rutas de servicio (más batería/pantalla en la descripción de laptops) y regex que garantiza ausencia de `setTimeout` invocando `speak()` en el HTML compilado.

---

## 4. Riesgos y Plan de Reversión

- **Riesgo técnico:** Bajo. No se cambiaron rutas, URLs canónicas, `package.json`, lógica de envío de formularios ni infraestructura externa.
- **Riesgo visual:** Mínimo. Los estilos agregados en `Hero.astro` y `[servicio].astro` usan los tokens de color existentes (`--color-dark-surface`, `--color-surface-alt`, `--color-success`, `--color-focus-inverse`) y pasaron contraste WCAG 2.2 AA en axe-core. Se recomienda una revisión visual rápida en escritorio y móvil antes de fusionar.
- **Riesgo de telemetría:** Bajo. `data-no-wa-track="1"` únicamente aplica al enlace de respaldo post-envío de `#contactForm`; todos los botones directos de WhatsApp y teléfono siguen registrándose normalmente.
- **Reversión inmediata si no se desea aplicar la rama (antes de push/merge):**
  ```powershell
  git checkout main
  git branch -D feat/egm-seo-comercial-20261222
  ```
- **Reversión si llegara a fusionarse en el futuro y se necesitara deshacer:**
  ```powershell
  git revert <commit-de-esta-rama>
  ```

---

## 5. Lista de Verificación Previa a Autorizar Merge / Despliegue

1. Revisar manualmente este plan y `DICTAMEN_EGM_SEO_NOVOTEC_2026-12-22.md`.
2. Ejecutar prueba manual con **NVDA en Windows** (portada, accesos rápidos, `/reparacion-de-laptops/` y botón opcional de saludo navideño).
3. Ejecutar prueba manual con **TalkBack en Android** en pantalla móvil (áreas táctiles de 44 px, lectura de `.service-trust-strip` y menú móvil).
4. Comprobar en Google Search Console (Inspección de URLs) el estado actualizado de `https://novotec.mx/instalacion-de-windows/`.
5. Autorizar explícitamente `git push`, creación de PR hacia `main`, ejecución del workflow `Validación SEO y accesibilidad` en GitHub Actions y posterior fusión.
