export interface LocalServiceFaq {
  question: string;
  answer: string;
}

export interface LocalServiceIntentSection {
  heading: string;
  summary: string;
  bullets: string[];
}

export interface LocalServiceCrossLink {
  slug: string;
  label: string;
  ariaLabel: string;
}

export interface LocalService {
  id: string;
  slug: string;
  navLabel: string;
  serviceScope: 'local' | 'remote-latam';
  schemaServiceName: string;
  title: string;
  seoTitle: string;
  description: string;
  leadSummary: string;
  intro: string;
  intentSection?: LocalServiceIntentSection;
  symptoms: string[];
  processSteps: string[];
  benefits: string[];
  limitations: string[];
  advice: string;
  areaNote: string;
  ctaLabel: string;
  whatsappMessage: string;
  crossLinks?: LocalServiceCrossLink[];
  faqs: LocalServiceFaq[];
  relatedSlugs: string[];
}

export const localServices: LocalService[] = [
  {
    id: "laptops",
    slug: "reparacion-de-laptops",
    navLabel: "Reparación de laptops",
    serviceScope: "local",
    schemaServiceName: "Reparación de laptops en Hermosillo y Sonora",
    title: "Reparación de laptops en Hermosillo",
    seoTitle: "Reparación de Laptops en Hermosillo | Cotiza en Novotec",
    description: "¿Tu laptop no enciende, no carga o se calienta? Diagnóstico de fallas y presupuesto antes de reparar. Atención en Hermosillo con cita. Cotiza por WhatsApp.",
    leadSummary: "Reparación de laptops en Hermosillo y Sonora (laptop repair): diagnosticamos problemas de encendido, pantalla, bisagras, pantalla azul y sobrecalentamiento antes de recomendar refacciones.",
    intro: "Si tu laptop no enciende, arroja pantalla azul o sufre sobrecalentamiento por el clima de Sonora, evaluamos por separado cargador, batería, memoria, almacenamiento y sistema térmico para darte un diagnóstico honesto por escrito antes de autorizar piezas.",
    intentSection: {
      heading: "Mi laptop no enciende o muestra pantalla azul: qué revisamos primero",
      summary: "Antes de asumir daño irreparable de tarjeta madre, seguimos un orden de pruebas que descarta fallas simples y protege tus archivos:",
      bullets: [
        "Verificación del eliminador/cargador, LED de carga, batería y falso contacto en el centro de carga.",
        "Prueba aislada de módulos de memoria RAM, almacenamiento (SMART) y temperatura interna cuando el equipo se apaga o reinicia.",
        "Lectura del código de detención de pantalla azul para distinguir controlador corrupto, calentamiento o falla de componente físico."
      ]
    },
    symptoms: [
      "Laptop que no enciende, no carga o tiene falso contacto en el conector",
      "Batería que dura poco, no carga o provoca apagados al desconectar el cargador",
      "Pantalla rota, con líneas, parpadeo o sin iluminación",
      "Bisagras sueltas, carcasa abriéndose al cerrar o teclado con fallas",
      "Sobrecalentamiento, ventilador ruidoso y apagados repentinos",
      "Pantalla azul de Windows, reinicios inesperados o errores que aparecen después de unos minutos de uso"
    ],
    processSteps: [
      "Revisión externa del cargador, batería y señales de encendido sin desarme innecesario.",
      "Inspección interna de flex, memoria, almacenamiento, sistema de enfriamiento o placa base.",
      "Entrega de presupuesto claro por WhatsApp o teléfono antes de instalar cualquier refacción.",
      "Pruebas de estabilidad, temperatura y carga previa a la entrega."
    ],
    benefits: [
      "Atención para marcas comerciales y profesionales como HP, Dell, Lenovo, ASUS, Acer y Apple Mac.",
      "Evitas cambiar piezas funcionales gracias a pruebas por componente.",
      "Limpieza interna preventiva disponible para reducir el estrés térmico en el clima de Hermosillo."
    ],
    limitations: [
      "El tiempo y costo final dependen de la falla detectada y la disponibilidad de la refacción específica.",
      "En derrames de líquidos, el éxito depende de la rapidez de atención y del nivel de corrosión interna."
    ],
    advice: "Ten a la mano tu cargador si aún lo conservas e indícanos si hubo caídas o derrames. Si cayó líquido sobre la laptop, desconéctala de inmediato y evita volver a encenderla.",
    areaNote: "Servicio de área en Hermosillo, Sonora, con atención presencial previa cita y contacto directo por WhatsApp o llamada.",
    ctaLabel: "Cotizar reparación de laptop por WhatsApp",
    whatsappMessage: "Hola Novotec, necesito revisar mi laptop en Hermosillo (no enciende / falla de pantalla / calor). ¿Me pueden cotizar diagnóstico?",
    crossLinks: [
      {
        slug: "reparacion-de-computadoras",
        label: "Ver reparación de PC de escritorio",
        ariaLabel: "Ir al servicio de reparación de computadoras de escritorio en Hermosillo"
      },
      {
        slug: "optimizacion-de-computadoras",
        label: "Optimizar laptop con SSD y RAM",
        ariaLabel: "Ir al servicio de instalación de SSD y optimización en Hermosillo"
      }
    ],
    faqs: [
      {
        question: "¿Por qué mi laptop muestra una pantalla azul y se reinicia sola?",
        answer: "Puede deberse a controladores, memoria RAM, almacenamiento, temperatura u otros problemas de hardware o software. Si puedes, anota el código de detención y cuándo ocurre. Evita encenderla repetidamente si se calienta demasiado y respalda tus archivos si el equipo permanece estable. Revisamos los registros de Windows y los componentes antes de recomendar una reparación."
      },
      {
        question: "¿Pueden reparar bisagras flojas o dañadas sin cambiar toda la laptop?",
        answer: "En muchos modelos es posible reforzar o restaurar los puntos de sujeción de las bisagras para evitar que la carcasa siga rompiéndose o dañe el cable de video."
      },
      {
        question: "¿Debo tener el cargador a la mano al revisar mi laptop?",
        answer: "Sí, es muy recomendable contar con el cargador cuando esté disponible, ya que permite descartar si el problema viene del eliminador de corriente o del equipo."
      },
      {
        question: "¿Cuánto cuesta reparar una laptop en Hermosillo?",
        answer: "El costo depende de la falla y de si requiere refacciones. Primero revisamos síntomas y componentes; te explicamos el diagnóstico y solicitamos tu autorización antes de instalar piezas. Puedes enviar el modelo y los síntomas por WhatsApp para iniciar la valoración."
      },
      {
        question: "¿Cuánto tarda el diagnóstico de una laptop?",
        answer: "Depende de los síntomas, las pruebas necesarias y la disponibilidad de atención. Al conocer el modelo y la falla te indicamos un plazo estimado, sin cambiar piezas antes de tu autorización."
      },
      {
        question: "¿Ofrecen garantía en la reparación de laptops?",
        answer: "Sí. Los trabajos realizados y las refacciones instaladas cuentan con garantía por escrito conforme al alcance acordado del servicio."
      },
      {
        question: "¿Respaldan mis archivos antes de reparar una laptop?", 
        answer: "Cuando el almacenamiento está sano y el trabajo implica riesgo o cambio de sistema, te proponemos respaldo previo acordado antes de intervenir."
      }
    ],
    relatedSlugs: [
      "optimizacion-de-computadoras",
      "recuperacion-de-datos",
      "instalacion-de-windows"
    ]
  },
  {
    id: "pc",
    slug: "reparacion-de-computadoras",
    navLabel: "Reparación y soporte de PC",
    serviceScope: "local",
    schemaServiceName: "Reparación y servicio técnico de computadoras en Hermosillo",
    title: "Reparación y servicio técnico de computadoras en Hermosillo",
    seoTitle: "Reparación de Computadoras en Hermosillo | Novotec",
    description: "¿Tu PC no enciende, se reinicia o da pantalla azul? Reparación de computadoras en Hermosillo a domicilio o con cita. Cotiza diagnóstico por WhatsApp.",
    leadSummary: "Servicio técnico integral y reparación de computadoras en Hermosillo y Sonora para hogar, oficina, comercio y PC gamer, con atención a domicilio o por cita programada.",
    intro: "Los apagones súbitos, la falta de señal en el monitor o la pantalla azul en una PC de escritorio suelen deberse a fuente de poder, RAM, gráfica o polvo acumulado por el calor local. Revisamos cada componente con transparencia antes de cotizar piezas.",
    intentSection: {
      heading: "Servicio técnico a domicilio en Hermosillo y fallas de pantalla azul en PC",
      summary: "Coordinamos la modalidad más práctica según la falla de tu equipo de escritorio sin exponer tus datos:",
      bullets: [
        "Atención a domicilio en Hermosillo para diagnóstico inicial, periféricos, red local o mantenimiento preventivo ligero frente a ti.",
        "Revisión eléctrica y pruebas de banco con cita programada cuando se requiere medir fuente de poder, RAM o estabilidad prolongada.",
        "Atención a pantalla azul en PC de escritorio revisando controladores, temperatura de gabinete, energía y salud del almacenamiento."
      ]
    },
    symptoms: [
      "La computadora enciende ventiladores pero no da señal en el monitor",
      "Pantalla azul de Windows o reinicios súbitos bajo carga de trabajo o juegos",
      "Ruido excesivo de ventiladores y acumulación severa de polvo o calor",
      "Fallas en fuente de poder, puertos, memoria RAM o unidad de almacenamiento"
    ],
    processSteps: [
      "Verificación eléctrica inicial de fuente de poder y conexiones internas.",
      "Pruebas aisladas de memoria RAM, almacenamiento y video para detectar el componente exacto con falla.",
      "Mantenimiento interno, retiro de polvo y cambio de pasta térmica cuando el caso lo requiere.",
      "Autorización previa del presupuesto por parte del cliente antes de reemplazar piezas."
    ],
    benefits: [
      "Mantenimiento adaptado al calor y polvo característicos de Hermosillo para alargar la vida útil del equipo.",
      "Atención tanto a equipos de oficina y punto de venta como a PC armadas y gamer.",
      "Diagnóstico transparente para evitar compras innecesarias de refacciones."
    ],
    limitations: [
      "No realizamos microsoldadura avanzada de circuitos integrados de placa base cuando el daño supera el reemplazo modular; en ese caso informamos con honestidad la alternativa conveniente.",
      "Los precios dependen de la pieza específica y cotización vigente de refacciones."
    ],
    advice: "Cuéntanos si el problema empezó tras una variación eléctrica, traslado o cambio reciente de piezas, y si la PC emite algún patrón de pitidos o luces.",
    areaNote: "Servicio técnico a domicilio o con cita programada en Hermosillo, Sonora, para hogares, oficinas y PC armadas.",
    ctaLabel: "Cotizar servicio técnico de PC por WhatsApp",
    whatsappMessage: "Hola Novotec, necesito servicio técnico o reparación para mi computadora en Hermosillo. ¿Tienen disponibilidad?",
    crossLinks: [
      {
        slug: "reparacion-de-laptops",
        label: "Ver reparación de laptops",
        ariaLabel: "Ir al servicio de reparación de laptops en Hermosillo"
      },
      {
        slug: "optimizacion-de-computadoras",
        label: "Mejorar velocidad con SSD o RAM",
        ariaLabel: "Ir al servicio de instalación de SSD y optimización de computadoras"
      }
    ],
    faqs: [
      {
        question: "¿Realizan mantenimiento preventivo a PC gamer y estaciones de diseño?",
        answer: "Sí. Efectuamos limpieza profunda segura antiestática, revisión de flujo de aire, ventiladores y renovación de pasta térmica previa evaluación del equipo."
      },
      {
        question: "¿Qué hago si mi computadora se apaga sola cuando hace calor en Hermosillo?",
        answer: "Evita forzarla encendida repetidamente; suele indicar protección térmica por suciedad, ventilador detenido o falla en la fuente. Conviene revisarla antes de que dañe otro componente."
      },
      {
        question: "¿Pueden diagnosticar solo el gabinete sin mover monitor ni teclado?",
        answer: "Sí, en la mayoría de los casos basta con el gabinete (CPU) y su cable de corriente, salvo que sospechemos falla del monitor o periférico."
      },
      {
        question: "¿Cuánto cuesta revisar una computadora que no enciende?",
        answer: "La cotización depende de los síntomas y las pruebas necesarias. No suponemos que la fuente de poder o la tarjeta madre estén dañadas sin revisarlas. Escríbenos el modelo, lo que ocurre al encender y si hubo alguna variación eléctrica para orientarte sobre la modalidad de atención."
      },
      {
        question: "¿Ofrecen servicio técnico de computadoras a domicilio en Hermosillo?", 
        answer: "Sí. Atendemos a domicilio en Hermosillo problemas de configuración, periféricos, mantenimiento básico y valoración inicial; si el equipo requiere pruebas eléctricas prolongadas, coordinamos recepción por cita."
      }
    ],
    relatedSlugs: [
      "optimizacion-de-computadoras",
      "instalacion-de-windows",
      "eliminacion-de-virus"
    ]
  },
  {
    id: "lentas",
    slug: "optimizacion-de-computadoras",
    navLabel: "SSD y optimización de PC",
    serviceScope: "local",
    schemaServiceName: "Instalación de SSD y optimización de computadoras en Hermosillo",
    title: "Instalación de SSD y optimización de computadoras lentas en Hermosillo",
    seoTitle: "Optimización Windows 10/11 y SSD en Hermosillo | Novotec",
    description: "Optimización de Windows 10 y 11 por $299 MXN en Hermosillo. Instalación o actualización de SSD sin perder archivos (cotizada aparte) por WhatsApp.",
    leadSummary: "¿Windows 10 u 11 tarda mucho en iniciar? Promoción de optimización de Windows por $299 MXN en Hermosillo. Evaluamos el equipo y mejoramos el inicio y la configuración sin prometer resultados imposibles. SSD, RAM y refacciones se cotizan por separado.",
    intro: "Cuando el Administrador de tareas marca disco al 100% constante o los programas se congelan, el cuello de botella suele ser un disco duro mecánico antiguo o poca RAM. Realizamos optimización de Windows 10 y 11, así como instalación y actualización de SSD SATA o M.2 NVMe con migración ordenada de tus archivos previa revisión SMART.",
    intentSection: {
      heading: "Quiero cambiar mi disco duro por un SSD sin perder mis archivos",
      summary: "Elegimos entre clonación directa o instalación limpia según la salud real de tu unidad actual:",
      bullets: [
        "Verificación previa si tu laptop o PC admite SSD de 2.5\" SATA o ranura M.2 NVMe de mayor ancho de banda.",
        "Clonación ordenada cuando el disco actual está sano, o respaldo verificado de fotos/documentos e instalación limpia cuando existen sectores dañados.",
        "Evaluación honesta de memoria RAM y depuración de aplicaciones que arrancan solas con Windows."
      ]
    },
    symptoms: [
      "Windows 10 u 11 responde lento y tiene demasiados programas al inicio",
      "Windows demora varios minutos en iniciar y abrir el navegador",
      "Uso de disco al 100% constante o congelamientos al cambiar de ventana",
      "Poca memoria RAM disponible para videollamadas, ofimática o estudio",
      "Lentitud progresiva en laptops o PC de escritorio con disco mecánico"
    ],
    processSteps: [
      "Evaluación de salud del disco actual (SMART), ranuras disponibles y tipo compatible (SATA o NVMe).",
      "Respaldo preventivo o clonación ordenada según el estado físico de la unidad existente.",
      "Instalación de unidad de estado sólido (SSD) y/o módulos de memoria RAM compatibles.",
      "Limpieza de procesos de inicio innecesarios y verificación de respuesta fluida.",
      "En la optimización básica de $299 MXN: revisión de inicio, configuración y ajustes de rendimiento aplicables, con explicación y autorización antes de los cambios."
    ],
    benefits: [
      "Reducción drástica de tiempos de encendido y apertura de programas cuando se migra de disco mecánico HDD a SSD.",
      "Protección de tus documentos, fotos y cuentas durante el proceso.",
      "Alternativa económica frente a adquirir una computadora nueva cuando el procesador sigue vigente."
    ],
    limitations: [
      "Una actualización a SSD o RAM acelera notablemente el uso cotidiano y de oficina, pero no convierte un procesador antiguo o sin tarjeta gráfica en equipo para juegos pesados o edición 3D exigente.",
      "Si el disco original presenta sectores dañados severos, priorizamos rescatar datos e instalar sistema limpio en lugar de clonar errores.",
      "La promoción de optimización de Windows por $299 MXN no incluye SSD, RAM, refacciones, licencias, recuperación de datos ni reparación de fallas físicas; esos trabajos requieren cotización aparte."
    ],
    advice: "Comparte el modelo de tu computadora o laptop y cuánta información aproximada deseas conservar para orientarte mejor sobre capacidad de SSD y RAM.",
    areaNote: "Actualización y mantenimiento de equipos en Hermosillo, Sonora.",
    ctaLabel: "Solicitar optimización de Windows por $299 por WhatsApp",
    whatsappMessage: "Hola Novotec, me interesa la optimización de Windows por $299 MXN en Hermosillo. ¿Qué incluye para mi equipo y cuándo pueden atenderme?",
    crossLinks: [
      {
        slug: "instalacion-de-windows",
        label: "Ver formateo e instalación de Windows",
        ariaLabel: "Ir al servicio de formateo e instalación de Windows en Hermosillo"
      },
      {
        slug: "reparacion-de-laptops",
        label: "Ver mantenimiento térmico de laptops",
        ariaLabel: "Ir al servicio de reparación y mantenimiento de laptops en Hermosillo"
      }
    ],
    faqs: [
      {
        question: "¿Qué incluye la optimización de Windows por $299 MXN?",
        answer: "La promoción corresponde a revisión y ajustes básicos de rendimiento de Windows 10 u 11, como programas de inicio y configuración aplicable al equipo. Explicamos los cambios antes de realizarlos. No incluye disco SSD, memoria RAM, refacciones, licencias ni reparación de daños físicos, que se cotizan por separado; los resultados dependen del estado del equipo."
      },
      {
        question: "¿Pierdo mis archivos o programas al cambiar mi disco a SSD?",
        answer: "No. Antes de retirar o sustituir la unidad evaluamos si conviene clonar tu sistema sano o realizar respaldo previo e instalación limpia para preservar tus documentos y fotos."
      },
      {
        question: "¿Conviene más instalar un SSD o ampliar la memoria RAM?",
        answer: "Si tu equipo aún tiene disco duro mecánico tradicional, el salto a SSD suele dar la mejora más notoria en rapidez general; si ya tienes SSD y usas varias aplicaciones pesadas a la vez, la RAM adicional marca la diferencia."
      },
      {
        question: "¿Vale la pena optimizar una laptop de varios años?",
        answer: "En la mayoría de laptops con procesador Intel Core o AMD de generaciones compatibles sí resulta muy rentable; siempre revisamos primero el estado general del equipo antes de recomendar gasto."
      },
      {
        question: "¿Cómo sé si mi computadora es compatible con SSD SATA o M.2 NVMe?",
        answer: "Con el modelo exacto de tu laptop o placa base verificamos qué ranuras admite tu equipo; si nos envías el modelo por WhatsApp te orientamos antes de comprar."
      }
    ],
    relatedSlugs: [
      "instalacion-de-windows",
      "reparacion-de-laptops",
      "recuperacion-de-datos"
    ]
  },
  {
    id: "antivirus",
    slug: "eliminacion-de-virus",
    navLabel: "Eliminación de virus",
    serviceScope: "local",
    schemaServiceName: "Eliminación de virus y malware en Hermosillo",
    title: "Eliminación de virus y limpieza de malware en Hermosillo",
    seoTitle: "Eliminación de Virus y Malware en Hermosillo | Novotec",
    description: "Eliminación de virus, malware y ventanas emergentes en Hermosillo resguardando tus documentos y limpiando memorias USB. Cotiza revisión por WhatsApp.",
    leadSummary: "Desinfección profunda de virus, adware y secuestro de navegador en Hermosillo priorizando limpiar sin formatear cuando Windows conserva su integridad.",
    intro: "Los anuncios invasivos, extensiones ocultas y USB llenas de accesos directos ponen en riesgo tus cuentas y archivos. Depuramos tareas programadas, navegadores y memorias USB; si es un caso leve de navegador, podemos evaluarlo también en soporte remoto.",
    intentSection: {
      heading: "Desinfección segura sin formatear y cuándo aplica soporte remoto",
      summary: "Evaluamos el nivel de compromiso antes de proponer reinstalación:",
      bullets: [
        "Limpieza manual de adware, tareas ocultas y extensiones sin tocar documentos cuando no hay cifrado ni corrupción severa.",
        "Desinfección conjunta de memorias USB con accesos directos para cortar reinfecciones.",
        "En casos leves de navegador o publicidad emergente con red estable, puede atenderse a distancia vía nuestro servicio de soporte técnico remoto."
      ]
    },
    symptoms: [
      "Ventanas emergentes constantes y avisos falsos de supuestos virus o premios",
      "Cambio sin permiso de buscador o página de inicio en Chrome o Edge",
      "Programas desconocidos, consumo alto de memoria o accesos directos extraños en USB",
      "Desaceleración repentina acompañada de actividad sospechosa de red"
    ],
    processSteps: [
      "Aislamiento de red si existe riesgo activo y respaldo preventivo de archivos personales.",
      "Escaneo profundo y limpieza manual de tareas programadas, servicios y entradas persistentes.",
      "Depuración de extensiones, perfiles y configuraciones alteradas de navegadores web.",
      "Verificación final de estabilidad, actualizaciones de seguridad y activación de protección base."
    ],
    benefits: [
      "Se prioriza limpiar el equipo sin formatear cuando el sistema operativo conserva integridad.",
      "Revisión completa de navegadores y memorias USB asociadas para evitar reinfección inmediata.",
      "Orientación clara sobre higiene de contraseñas y prevención cotidiana."
    ],
    limitations: [
      "Si el equipo sufrió cifrado por ransomware o daño severo en archivos críticos de Windows, desinfectar sin reinstalar puede ser insuficiente; en ese escenario recomendamos respaldo seguro y formateo limpio.",
      "Ninguna limpieza sustituye el cambio inmediato de contraseñas desde otro dispositivo si hubo robo previo de sesiones."
    ],
    advice: "Si notas movimientos raros en tus cuentas bancarias, correo o redes sociales, desconecta la computadora de internet y cambia tus claves desde un teléfono seguro mientras coordinamos revisión.",
    areaNote: "Servicio presencial en Hermosillo y opciones remotas según el grado de infección.",
    ctaLabel: "Solicitar desinfección de virus por WhatsApp",
    whatsappMessage: "Hola Novotec, mi computadora muestra anuncios extraños o tiene virus en Hermosillo. Quiero desinfección protegiendo mis archivos.",
    crossLinks: [
      {
        slug: "soporte-tecnico-remoto",
        label: "Consultar si aplica limpieza por soporte remoto",
        ariaLabel: "Ir al servicio de soporte técnico remoto en español"
      }
    ],
    faqs: [
      {
        question: "¿Siempre hay que formatear para quitar un virus?",
        answer: "No necesariamente. Cuando la infección corresponde a adware, secuestradores de navegador o malware común que no corrompió el sistema, podemos desinfectar conservando tus programas y archivos."
      },
      {
        question: "¿Pueden limpiar también mis memorias USB infectadas con accesos directos?",
        answer: "Sí. Es muy frecuente que los accesos directos vuelvan al conectar una USB sin limpiar; revisamos los medios externos junto con el equipo para cortar el ciclo."
      },
      {
        question: "¿Qué pasa si el navegador sigue abriendo anuncios después de borrar un programa?",
        answer: "Muchos anuncios viven en extensiones ocultas, permisos de notificaciones push o tareas programadas de Windows; nuestra limpieza revisa exactamente esos tres puntos."
      }
    ],
    relatedSlugs: [
      "instalacion-de-windows",
      "soporte-tecnico-remoto",
      "recuperacion-de-datos"
    ]
  },
  {
    id: "software",
    slug: "instalacion-de-windows",
    navLabel: "Instalación de Windows",
    serviceScope: "local",
    schemaServiceName: "Formateo e instalación de Windows en Hermosillo",
    title: "Formateo e Instalación de Windows en Hermosillo",
    seoTitle: "Instalación de Windows 10 y 11 en Hermosillo | Novotec",
    description: "Formateo e instalación de Windows 10 y 11 en Hermosillo con respaldo previo de tus archivos y drivers oficiales listos. Cotiza hoy por WhatsApp.",
    leadSummary: "Formateo limpio e instalación profesional de Windows en Hermosillo con respaldo previo verificado de documentos, controladores oficiales y opción conjunta de disco SSD.",
    intro: "Cuando necesitas instalar Windows desde cero por actualizaciones dañadas, pantalla azul persistente o estreno de SSD, confirmamos contigo qué carpetas se respaldan antes de tocar la partición y dejamos controladores oficiales funcionando.",
    intentSection: {
      heading: "Necesito instalar Windows o corregir pantalla azul persistente sin perder fotos",
      summary: "Antes de formatear descartamos daño físico de disco para no reinstalar sobre una unidad fallando:",
      bullets: [
        "Comprobación SMART del almacenamiento y respaldo verificado de documentos, fotos y descargas acordadas.",
        "Instalación limpia con licencia válida del usuario (digital vinculada al equipo o proporcionada por ti) y controladores oficiales de Wi-Fi, audio y video.",
        "Si usas lector de pantalla NVDA, podemos dejarlo configurado desde el primer arranque."
      ]
    },
    symptoms: [
      "Windows no inicia, entra en bucle de reparación automática o muestra pantallas azules",
      "Sistema lento por archivos acumulados, fallos graves o entrega de equipo a otro usuario",
      "Instalación limpia tras cambio de disco duro a SSD",
      "Falta de audio, Wi-Fi o resolución correcta por controladores dañados"
    ],
    processSteps: [
      "Revisión de salud del disco (SMART) y confirmación de archivos, carpetas y favoritos a respaldar.",
      "Respaldo preventivo verificado antes de restablecer la unidad e iniciar la instalación.",
      "Instalación limpia de la versión de Windows compatible y descarga de controladores oficiales del fabricante.",
      "Configuración básica de actualizaciones, navegador, lector PDF/ofimática y retorno ordenado de tus archivos."
    ],
    benefits: [
      "Sistema ágil, libre de software basura preinstalado y con drivers oficiales estables.",
      "Cuidado estricto de tus documentos, fotos y carpetas personales acordadas.",
      "Configuración accesible disponible (incluyendo ajustes para usuarios de lector de pantalla NVDA si lo requieres)."
    ],
    limitations: [
      "Requiere contar con licencia válida de Windows (digital vinculada al equipo o proporcionada por el cliente) y claves de software propietario que necesites reinstalar.",
      "Si el disco duro físico presenta fallas graves de lectura, debe atenderse o reemplazarse la unidad antes de reinstalar."
    ],
    advice: "Anota qué programas específicos utilizas en tu trabajo o escuela y ten a la mano las licencias de aplicaciones especializadas antes de la intervención.",
    areaNote: "Servicio a domicilio o con cita programada dentro de Hermosillo, Sonora.",
    ctaLabel: "Cotizar instalación de Windows por WhatsApp",
    whatsappMessage: "Hola Novotec, necesito formatear o instalar Windows en Hermosillo protegiendo mis archivos. ¿Me pueden cotizar?",
    crossLinks: [
      {
        slug: "optimizacion-de-computadoras",
        label: "Combinar con instalación de SSD nuevo",
        ariaLabel: "Ir al servicio de instalación de SSD para combinar con Windows limpio"
      }
    ],
    faqs: [
      {
        question: "¿Hacen formateo sin borrar mis fotos, documentos o archivos de trabajo?",
        answer: "Sí. El respaldo preventivo es el paso previo obligatorio cuando tus archivos siguen accesibles; verificamos contigo qué carpetas se conservan antes de restablecer el sistema."
      },
      {
        question: "¿Después de reinstalar Windows quedan funcionando el Wi-Fi, sonido y cámara?",
        answer: "Sí. Instalamos los controladores oficiales correspondientes al modelo exacto de tu equipo para que video, red, audio y puertos funcionen correctamente."
      },
      {
        question: "¿Pueden instalar Windows junto con SSD nuevo en el mismo servicio?",
        answer: "Sí, es la combinación más común y efectiva para renovar un equipo lento con almacenamiento limpio y rápido."
      }
    ],
    relatedSlugs: [
      "optimizacion-de-computadoras",
      "recuperacion-de-datos",
      "eliminacion-de-virus"
    ]
  },
  {
    id: "recuperacion",
    slug: "recuperacion-de-datos",
    navLabel: "Recuperación de datos",
    serviceScope: "local",
    schemaServiceName: "Recuperación de datos y archivos en Hermosillo",
    title: "Recuperación de datos y rescate de archivos en Hermosillo",
    seoTitle: "Recuperación de Datos y Archivos en Hermosillo | Novotec",
    description: "¿Perdiste archivos en disco duro, SSD o USB? No lo formatees: evaluación confidencial de recuperación de datos en Hermosillo. Escríbenos por WhatsApp.",
    leadSummary: "Rescate lógico y respaldo confidencial de fotografías, documentos y bases de trabajo en Hermosillo con protocolo no destructivo y más de 25 años de criterio técnico.",
    intro: "Si Windows pide formatear una memoria USB o desaparecieron carpetas importantes, cada nueva escritura sobrescribe datos útiles. Evaluamos primero la recuperabilidad lógica antes de cotizar el rescate, con honestidad sobre límites físicos o de SSD.",
    intentSection: {
      heading: "Qué hacer de inmediato si necesito recuperar mis archivos",
      summary: "Tres pasos urgentes para no perder la posibilidad de rescate antes de la revisión técnica:",
      bullets: [
        "No pulses 'Formatear disco', no ejecutes chkdsk automático ni instales programas encima de la unidad afectada.",
        "Si el disco emite clics repetitivos o se desconecta solo, desconéctalo para evitar desgaste mecánico mayor.",
        "Comunícate para una evaluación lógica no destructiva bajo estricta confidencialidad, sin promesas irreales ni falsos laboratorios de cuarto limpio."
      ]
    },
    symptoms: [
      "Windows muestra 'Necesita formatear el disco en la unidad' al conectar USB o disco externo",
      "Carpetas o fotografías eliminadas accidentalmente sin copia de seguridad",
      "Partición en formato RAW o unidad que aparece lenta o intermitente en el explorador",
      "Equipo que ya no enciende pero conserva información importante en su disco interno"
    ],
    processSteps: [
      "Recepción y bloqueo estricto de escritura sobre el medio original para evitar sobrescribir bloques.",
      "Evaluación inicial del estado físico y lógico (cuando es viable, trabajando sobre imagen o clon sector por sector).",
      "Informe honesto sobre qué archivos o estructura son recuperables antes de continuar.",
      "Entrega de la información rescatada en una unidad de almacenamiento sana proporcionada o acordada."
    ],
    benefits: [
      "Trato confidencial y privado de tus documentos personales, contables o escolares.",
      "Evitas herramientas automáticas destructivas que terminan dañando tablas de archivos.",
      "Valoración previa honesta antes de tomar decisiones costosas."
    ],
    limitations: [
      "Ningún servicio serio puede garantizar el 100% de recuperación de datos: la viabilidad depende de si los sectores fueron sobrescritos (especialmente crítico en SSD con comando TRIM activo) o si existe daño mecánico/electrónico severo.",
      "Casos que requieren apertura física en cuarto limpio (platos golpeados o cabezales trabados con chasquidos) requieren laboratorio especializado de hardware, y te lo indicaremos con total transparencia desde el inicio."
    ],
    advice: "Detén cualquier uso de la unidad afectada de inmediato: NO aceptes la ventana de formateo, NO guardes archivos nuevos ahí y si el disco emite clics repetitivos desconéctalo cuanto antes.",
    areaNote: "Atención en Hermosillo, Sonora, para medios extraíbles, discos de laptop y PC.",
    ctaLabel: "Consultar recuperación de datos por WhatsApp",
    whatsappMessage: "Hola Novotec, necesito recuperar archivos importantes de un disco o USB en Hermosillo. ¿Cómo procedemos sin dañar los datos?",
    faqs: [
      {
        question: "¿Qué NO debo hacer si Windows me pide formatear mi memoria USB o disco duro?",
        answer: "Nunca pulses 'Formatear disco' ni ejecutes reparaciones automáticas de chkdsk sin respaldo previo, porque modifican la estructura original y dificultan recuperar tus carpetas intactas."
      },
      {
        question: "¿Pueden verificar primero si mis archivos aún existen antes de cobrar la recuperación completa?",
        answer: "Realizamos una valoración previa del caso para explicarte el panorama real de recuperabilidad y cotizar según la complejidad detectada."
      },
      {
        question: "¿Cómo protegen la privacidad de mis documentos durante el proceso?",
        answer: "Los archivos únicamente se transfieren al medio de entrega acordado contigo bajo estricta confidencialidad, sin conservar copias comerciales innecesarias."
      }
    ],
    relatedSlugs: [
      "optimizacion-de-computadoras",
      "instalacion-de-windows",
      "reparacion-de-laptops"
    ]
  },
  {
    id: "remoto",
    slug: "soporte-tecnico-remoto",
    navLabel: "Soporte técnico remoto",
    serviceScope: "remote-latam",
    schemaServiceName: "Soporte técnico remoto en español para México y Latinoamérica",
    title: "Soporte técnico remoto en español para México y Latinoamérica",
    seoTitle: "Soporte Técnico Remoto en México y LATAM | Novotec",
    description: "Soporte técnico remoto en español desde Hermosillo para México y LATAM: Windows, impresoras y NVDA en sesión supervisada. Solicítala por WhatsApp.",
    leadSummary: "Asistencia técnica remota en español mediante sesión única supervisada desde Hermosillo para todo México y Latinoamérica: software, impresoras, Windows y lector de pantalla NVDA.",
    intro: "Respaldado por más de 25 años de experiencia técnica y certificación NVDA Expert 2025 (#00917), este servicio atiende fallas de configuración a distancia sin acceso desatendido posterior. Las reparaciones físicas presenciales se realizan exclusivamente en Hermosillo y Sonora.",
    intentSection: {
      heading: "Necesito soporte técnico remoto seguro en México o Latinoamérica",
      summary: "Claridad total antes de iniciar una sesión remota en español:",
      bullets: [
        "Funciona cuando el equipo enciende, carga Windows y cuenta con internet estable (errores de programas, correo, impresoras, NVDA o mantenimiento lógico).",
        "Sesión única frente a tu pantalla con autorización expresa: nunca pedimos contraseñas por chat ni queda acceso oculto al cerrar.",
        "Horarios de referencia: lunes a viernes 9:00–18:00 y sábados 9:00–14:00 hora de Hermosillo, Sonora (MST / UTC-7)."
      ]
    },
    symptoms: [
      "Errores de software, correo electrónico o actualizaciones pendientes de Windows",
      "Impresora que dejó de imprimir o aparece sin conexión en el equipo",
      "Desajustes en Chrome, Edge, paquetería de oficina o permisos de red",
      "Configuración, perfiles de voz o asesoría práctica en lector de pantalla NVDA"
    ],
    processSteps: [
      "Breve diagnóstico por WhatsApp para confirmar que el caso es apto para atención remota y que hay internet estable.",
      "Conexión segura de sesión única con tu autorización expresa (supervisas toda la sesión sin acceso desatendido).",
      "Corrección de configuración, pruebas en vivo junto contigo y cierre completo de la herramienta al terminar."
    ],
    benefits: [
      "Rapidez de atención sin desconectar cables ni trasladar tu equipo en Hermosillo.",
      "Disponible también a distancia para usuarios hispanohablantes fuera de Hermosillo, incluyendo soporte especializado NVDA.",
      "Cero acceso oculto posterior: la sesión termina cuando finaliza el soporte."
    ],
    limitations: [
      "No aplica si el equipo no enciende, no entra a Windows, perdió conectividad a internet o sufre una falla física de hardware.",
      "No te pediremos enviar contraseñas personales por mensaje de WhatsApp."
    ],
    advice: "Ten el equipo encendido con conexión estable a internet y describe brevemente qué programa o mensaje de error aparece en pantalla.",
    areaNote: "Soporte remoto en español para Hermosillo, Sonora, todo México y Latinoamérica (atención física presencial únicamente en Hermosillo, Sonora).",
    ctaLabel: "Solicitar soporte técnico remoto",
    whatsappMessage: "Hola Novotec, necesito soporte técnico remoto en español (Windows / impresora / NVDA). ¿Cómo agendamos sesión supervisada?",
    faqs: [
      {
        question: "¿Es seguro el soporte remoto? ¿Pueden volver a entrar después sin mi permiso?",
        answer: "La conexión funciona únicamente mientras tú compartes el código temporal de sesión y permaneces frente al equipo supervisando cada acción. Al cerrar la aplicación, el acceso termina por completo."
      },
      {
        question: "¿Brindan soporte remoto especializado para personas ciegas que usan NVDA?",
        answer: "Sí. Contamos con certificación NVDA Certified Expert 2025 para configurar sintetizadores, complementos, atajos y compatibilidad en aplicaciones cotidianas."
      },
      {
        question: "¿Atienden soporte técnico remoto en todo México y Latinoamérica?",
        answer: "Sí. Para fallas de software, impresoras, configuración o soporte NVDA atendemos de forma remota en español en todo México y Latinoamérica (horario de referencia MST / UTC-7 de Hermosillo). Las reparaciones físicas de hardware son exclusivas en Hermosillo, Sonora."
      }
    ],
    relatedSlugs: [
      "nvda-expert",
      "eliminacion-de-virus",
      "redes-wifi"
    ]
  },
  {
    id: "redes",
    slug: "redes-wifi",
    navLabel: "Redes Wi-Fi y conectividad",
    serviceScope: "local",
    schemaServiceName: "Configuración y soporte de redes Wi-Fi en Hermosillo",
    title: "Configuración y soporte de redes Wi-Fi en Hermosillo",
    seoTitle: "Redes Wi-Fi e Impresoras en Hermosillo | Novotec",
    description: "Soporte de redes Wi-Fi a domicilio en Hermosillo: zonas sin señal, routers, repetidores e impresoras compartidas en casa u oficina. Cotiza por WhatsApp.",
    leadSummary: "Atención a domicilio en Hermosillo para resolver zonas sin cobertura Wi-Fi, caídas por interferencia y configuración estable de impresoras compartidas en casa u oficina.",
    intro: "Agregar repetidores sin diagnóstico suele empeorar la latencia. Medimos señal, bandas 2.4 y 5 GHz, adaptadores de tus computadoras y comunicación con impresoras en red para estabilizar tu trabajo diario.",
    intentSection: {
      heading: "Cobertura Wi-Fi sin zonas muertas e impresoras compartidas en red",
      summary: "A domicilio en Hermosillo revisamos el trayecto completo entre módem, equipos e impresoras:",
      bullets: [
        "Separamos fallas de tarjeta Wi-Fi del equipo frente a interferencias del módem o caídas del proveedor de internet.",
        "Configuración de routers, puntos de acceso cableados y seguridad WPA2/WPA3 sin conflictos de IP en impresoras compartidas."
      ]
    },
    symptoms: [
      "Señal Wi-Fi débil o cortes frecuentes en recámaras u oficinas alejadas",
      "Computadora o laptop que se desconecta mientras el teléfono sí tiene internet",
      "Impresoras en red que desaparecen al reiniciar el módem o cambiar de Wi-Fi",
      "Necesidad de configurar router, punto de acceso cableado o contraseñas seguras"
    ],
    processSteps: [
      "Diagnóstico para separar si la falla proviene de la tarjeta de red del equipo, el router o la línea del proveedor (ISP).",
      "Revisión de ubicación física, interferencias, bandas 2.4 GHz / 5 GHz y asignación de direcciones para dispositivos clave.",
      "Configuración segura con cifrado WPA2/WPA3, nombre/clave ordenada y prueba de impresoras y equipos conectados."
    ],
    benefits: [
      "Estabilidad real en dispositivos de trabajo y punto de venta en hogar o pequeña oficina.",
      "Configuración ordenada para compartir impresoras sin conflictos constantes de IP.",
      "Mayor seguridad de tu red inalámbrica frente a accesos no autorizados."
    ],
    limitations: [
      "La optimización interna de red mejora cobertura y estabilidad dentro de tu inmueble, pero no puede aumentar el ancho de banda máximo contratado con tu proveedor de internet ni reparar averías externas de calle del ISP."
    ],
    advice: "Indícanos cuántas computadoras o impresoras necesitas conectar, en qué áreas cae la señal y con qué proveedor de internet trabajas.",
    areaNote: "Atención a domicilio en Hermosillo, Sonora, para hogares, despachos y negocios locales.",
    ctaLabel: "Cotizar soporte de red Wi-Fi por WhatsApp",
    whatsappMessage: "Hola Novotec, necesito soporte a domicilio para red Wi-Fi o impresora compartida en Hermosillo. ¿Me pueden cotizar?",
    faqs: [
      {
        question: "¿Configuran impresoras Wi-Fi para imprimir desde varias computadoras a la vez?",
        answer: "Sí. Configuramos la conexión inalámbrica o por red local y asignamos comunicación estable para evitar que Windows pierda la impresora tras reiniciar el módem."
      },
      {
        question: "¿Cómo saber si falla el módem de internet o la tarjeta Wi-Fi de mi laptop?",
        answer: "Verificamos conectividad con pruebas en distintos equipos y por cable Ethernet cuando está disponible; si es falla del adaptador de la laptop, también podemos resolverlo."
      },
      {
        question: "¿Atienden redes de hogares y oficinas pequeñas en Hermosillo?",
        answer: "Sí, cubrimos configuraciones domésticas, consultorios y oficinas en Hermosillo."
      }
    ],
    relatedSlugs: [
      "soporte-tecnico-remoto",
      "reparacion-de-laptops",
      "reparacion-de-computadoras"
    ]
  }
];
