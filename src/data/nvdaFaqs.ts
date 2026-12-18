export interface NvdaFaqItem {
  question: string;
  answer: string;
}

export const nvdaFaqs: NvdaFaqItem[] = [
  {
    question: "¿Qué incluye el soporte y la capacitación personalizada en NVDA?",
    answer: "Cubrimos desde instalación inicial, configuración de sintetizadores de voz y velocidad, selección de complementos confiables, atajos esenciales de navegación en Windows, Office y navegadores web, hasta resolución de bloqueos cotidianos con ejercicios prácticos."
  },
  {
    question: "¿Cómo se realizan las sesiones si vivo fuera de Hermosillo o en otro país de Latinoamérica?",
    answer: "Las asesorías fuera de Hermosillo y Sonora se atienden en línea mediante NVDA Remote u otra herramienta de sesión única supervisada, en español, coordinando la cita en referencia al horario de Hermosillo, Sonora (MST / UTC-7). La atención física presencial es exclusiva en Hermosillo."
  },
  {
    question: "¿La capacitación es apta para personas ciegas que inician desde cero, familiares o docentes?",
    answer: "Sí. Adaptamos el ritmo al nivel real de cada alumno, sin tecnicismos innecesarios y con guía auditiva clara basada en experiencia cotidiana real como usuario y técnico certificado."
  },
  {
    question: "¿Qué respalda la certificación NVDA Expert 00917 y realizan auditorías WCAG/IAAP?",
    answer: "La certificación NVDA Certified Expert 2025 (n.º 00917) fue otorgada por NV Access y acredita dominio técnico del lector NVDA. Realizamos pruebas funcionales reales con NVDA y teclado, aclarando con honestidad que no emitimos certificaciones oficiales WCAG ni IAAP."
  }
];
