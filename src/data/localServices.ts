export interface LocalServiceFaq {
  question: string;
  answer: string;
}

export interface LocalService {
  id: string;
  slug: string;
  title: string;
  seoTitle: string;
  description: string;
  leadSummary: string;
  intro: string;
  symptoms: string[];
  processSteps: string[];
  benefits: string[];
  limitations: string[];
  advice: string;
  areaNote: string;
  ctaLabel: string;
  faqs: LocalServiceFaq[];
  relatedSlugs: string[];
}

export const localServices: LocalService[] = [
  {
    id: "laptops",
    slug: "reparacion-de-laptops",
    title: "Reparación de laptops en Hermosillo",
    seoTitle: "Reparación de laptops en Hermosillo | Novotec",
    description: "Reparación de laptops en Hermosillo: pantalla, bisagras, teclado, batería, centro de carga y sobrecalentamiento. Diagnóstico previo y cotización por WhatsApp.",
    leadSummary: "Atención especializada para equipos portátiles en Hermosillo: revisamos fallas de energía, pantalla, bisagras y temperatura antes de sugerir el reemplazo de piezas.",
    intro: "Una pantalla negra o una laptop que no enciende no siempre implica pérdida total: puede deberse al cargador, memoria RAM, conector interno o protección térmica. Revisamos el equipo en banco para darte un diagnóstico claro antes de invertir en refacciones.",
    symptoms: [
      "Laptop que no enciende, no carga o tiene falso contacto en el conector",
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
    advice: "Trae tu cargador si aún lo conservas e indícanos si hubo caídas o derrames. Si cayó líquido sobre la laptop, desconéctala de inmediato y evita volver a encenderla.",
    areaNote: "Servicio de área en Hermosillo, Sonora, con atención presencial previa cita y contacto directo por WhatsApp o llamada.",
    ctaLabel: "Cotizar reparación de laptop por WhatsApp",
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
        question: "¿Debo llevar el cargador al entregar mi laptop a revisión?",
        answer: "Sí, es muy recomendable llevarlo cuando lo tengas disponible, ya que permite descartar si el problema está en el eliminador de corriente o en el equipo."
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
    title: "Reparación de computadoras de escritorio en Hermosillo",
    seoTitle: "Reparación de Computadoras en Hermosillo | Novotec",
    description: "Mantenimiento y reparación de computadoras de escritorio en Hermosillo para hogar, oficina y PC gamer. Diagnóstico eléctrico y térmico. Cotiza por WhatsApp.",
    leadSummary: "Diagnóstico eléctrico, mantenimiento preventivo y reparación de hardware para computadoras de escritorio, estaciones de trabajo y PC armadas o gamer en Hermosillo.",
    intro: "Los reinicios inesperados, los pitidos al arrancar o la falta de imagen en el monitor suelen originarse en la fuente de poder, módulos de memoria, tarjeta gráfica o acumulación de polvo y pasta térmica seca. Validamos cada componente por separado.",
    symptoms: [
      "La computadora enciende ventiladores pero no da señal en el monitor",
      "Reinicios o apagones bajo carga de trabajo o juegos",
      "Ruido excesivo de ventiladores y acumulación severa de polvo",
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
    areaNote: "Atención en Hermosillo, Sonora, para equipos domésticos, consultorios, oficinas y PC armadas.",
    ctaLabel: "Cotizar reparación de PC por WhatsApp",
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
        question: "¿Pueden diagnosticar solo el gabinete sin llevar monitor ni teclado?",
        answer: "Sí, en la mayoría de los casos basta con el gabinete (CPU) y su cable de corriente, salvo que sospechemos falla del monitor o periférico."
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
    title: "Optimización de computadoras e instalación de SSD en Hermosillo",
    seoTitle: "Optimización de PC y SSD en Hermosillo | Novotec",
    description: "Mantenimiento y optimización de computadoras lentas en Hermosillo: instalación de SSD, ampliación de RAM y limpieza de Windows sin perder tus datos. Cotiza hoy.",
    leadSummary: "Mejora la velocidad real de tu laptop o PC de escritorio en Hermosillo mediante diagnóstico de disco, actualización a unidad SSD, ampliación de RAM y depuración del sistema.",
    intro: "Cuando Windows tarda minutos en abrir o el disco duro permanece al 100% de uso, cambiar de equipo no siempre es necesario. Evaluamos el estado SMART de tu almacenamiento y la capacidad de memoria para proponerte la mejora con mejor relación costo-beneficio.",
    symptoms: [
      "Windows demora varios minutos en iniciar y abrir el navegador",
      "Uso de disco al 100% constante o congelamientos al cambiar de ventana",
      "Poca memoria RAM disponible para videollamadas, ofimática o estudio",
      "Lentitud progresiva en laptops o PC de escritorio con disco mecánico"
    ],
    processSteps: [
      "Evaluación de salud del disco actual (SMART), ranuras disponibles y tipo compatible (SATA o NVMe).",
      "Respaldo preventivo o clonación ordenada según el estado físico de la unidad existente.",
      "Instalación de unidad de estado sólido (SSD) y/o módulos de memoria RAM compatibles.",
      "Limpieza de procesos de inicio innecesarios y verificación de respuesta fluida."
    ],
    benefits: [
      "Reducción drástica de tiempos de encendido y apertura de programas cuando se migra de disco mecánico HDD a SSD.",
      "Protección de tus documentos, fotos y cuentas durante el proceso.",
      "Alternativa económica frente a adquirir una computadora nueva cuando el procesador sigue vigente."
    ],
    limitations: [
      "Una actualización a SSD o RAM acelera notablemente el uso cotidiano y de oficina, pero no convierte un procesador antiguo o sin tarjeta gráfica en equipo para juegos pesados o edición 3D exigente.",
      "Si el disco original presenta sectores dañados severos, priorizamos rescatar datos e instalar sistema limpio en lugar de clonar errores."
    ],
    advice: "Comparte el modelo de tu computadora o laptop y cuánta información aproximada deseas conservar para orientarte mejor sobre capacidad de SSD y RAM.",
    areaNote: "Actualización y mantenimiento de equipos en Hermosillo, Sonora.",
    ctaLabel: "Cotizar actualización a SSD por WhatsApp",
    faqs: [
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
    title: "Eliminación de virus y malware en Hermosillo",
    seoTitle: "Eliminación de virus en Hermosillo | Novotec",
    description: "¿Tu PC tiene virus, anuncios o ventanas emergentes? Eliminación de malware y virus en Hermosillo, con revisión de Windows y cuidado de tus archivos. Cotiza en Novotec.",
    leadSummary: "Desinfección controlada de computadoras Windows en Hermosillo: eliminamos adware, troyanos, extensiones maliciosas y software no deseado priorizando conservar tus archivos.",
    intro: "La publicidad invasiva, las redirecciones en Chrome o Edge y los programas instalados sin permiso ralentizan tu equipo y exponen tus cuentas. Analizamos qué tan comprometido está el sistema para desinfectarlo de raíz o recomendar respaldo si existe daño crítico.",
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
    title: "Formateo e Instalación de Windows en Hermosillo",
    seoTitle: "Formateo e Instalación de Windows en Hermosillo | Novotec",
    description: "Formateo e instalación de Windows en Hermosillo con respaldo preventivo de archivos, controladores oficiales y configuración limpia. Cotiza por WhatsApp.",
    leadSummary: "Formateo limpio e instalación profesional de Windows en Hermosillo, protegiendo previamente tus documentos importantes y dejando controladores oficiales listos para trabajar.",
    intro: "Una reinstalación desde cero devuelve estabilidad cuando Windows no arranca, acumula errores tras actualizaciones fallidas o estrena un disco SSD nuevo. Antes de borrar cualquier partición revisamos la salud del disco y acordamos el respaldo exacto de tu información.",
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
    areaNote: "Servicio a domicilio o en taller dentro de Hermosillo, Sonora.",
    ctaLabel: "Cotizar formateo e instalación de Windows",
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
    title: "Recuperación de datos y archivos en Hermosillo",
    seoTitle: "Recuperación de datos en Hermosillo | Novotec",
    description: "Recuperación de archivos borrados y datos de discos duros, SSD y memorias USB en Hermosillo. Evaluación cuidadosa sin formatear el medio original. Consulta a Novotec.",
    leadSummary: "Rescate lógico y respaldo cuidadoso de documentos, fotografías y bases de trabajo en Hermosillo cuando una unidad pide formatearse, desaparecieron carpetas o presenta fallas de lectura.",
    intro: "Cuando Windows pide formatear una memoria USB o un disco duro deja de abrir tus carpetas, cada escritura adicional reduce las posibilidades de rescate. Trabajamos bajo protocolo no destructivo para valorar recuperabilidad antes de avanzar.",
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
    title: "Soporte técnico remoto en Hermosillo y México",
    seoTitle: "Soporte técnico remoto en Hermosillo | Novotec",
    description: "Soporte técnico remoto en español desde Hermosillo: errores de Windows, impresoras, paquetería, correo y asesoría NVDA con sesión autorizada. Cotiza por WhatsApp.",
    leadSummary: "Asistencia técnica a distancia en español para resolver fallas de software, impresoras, correo y configuración de lector de pantalla NVDA sin mover tu computadora de casa u oficina.",
    intro: "Muchos inconvenientes de uso diario no requieren desarmar la computadora ni esperar traslados. Mediante sesión remota supervisada y autorizada por ti en cada momento, solucionamos fallas de configuración con total visibilidad de lo que ocurre en tu pantalla.",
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
    areaNote: "Atención remota para Hermosillo y usuarios de habla hispana en todo México.",
    ctaLabel: "Solicitar soporte técnico remoto",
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
        question: "¿Atienden soporte técnico remoto fuera de Hermosillo?",
        answer: "Sí, para incidencias de software, configuración o NVDA podemos atenderte a distancia en cualquier ciudad de México."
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
    title: "Configuración y soporte de redes WiFi en Hermosillo",
    seoTitle: "Redes WiFi y conectividad en Hermosillo | Novotec",
    description: "Configuración y soporte de redes WiFi en Hermosillo: cobertura inalámbrica, routers, repetidores e impresoras compartidas en hogar y oficina. Cotiza por WhatsApp.",
    leadSummary: "Solucionamos desconexiones, zonas sin cobertura e impresoras compartidas en casa u oficina en Hermosillo, distinguiendo si el fallo viene de tu router, tu equipo o el proveedor.",
    intro: "Una red lenta o intermitente rara vez se resuelve comprando repetidores al azar. Revisamos la configuración del router, canales con interferencia, adaptadores Wi-Fi de tus computadoras e impresoras en red para lograr una conexión estable y segura.",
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
    areaNote: "Atención en Hermosillo, Sonora, para hogares, despachos y negocios locales.",
    ctaLabel: "Cotizar soporte de red WiFi por WhatsApp",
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
