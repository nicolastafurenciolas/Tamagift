// ─────────────────────────────────────────────────────────────────
// Datos legales de Tamamochi (política de tratamiento de datos,
// Ley 1581 de 2012 y Decreto 1377 de 2013, hoy en el Decreto 1074 de
// 2015).
//
// ANTES DE VENDER: completa RESPONSABLE con tus datos reales. Mientras
// diga [COMPLETAR…], la página /privacidad lo muestra resaltado en
// rojo. Este texto es un borrador hecho por Claude, no asesoría legal:
// conviene que lo revise un abogado.
//
// Si cambias la política, cambia VERSION (y POLICY_VERSION en
// backend/main.py): cada regalo guarda qué versión se aceptó.
// ─────────────────────────────────────────────────────────────────

export const VERSION = '2026-12-14';

export const RESPONSABLE = {
  nombre: '[COMPLETAR: nombre completo o razón social]',
  documento: '[COMPLETAR: cédula o NIT]',
  ciudad: '[COMPLETAR: ciudad y dirección]',
  correo: '[COMPLETAR: correo para temas de datos]',
  telefono: '[COMPLETAR: teléfono o WhatsApp]',
};

export const isPlaceholder = (v) => typeof v === 'string' && v.startsWith('[COMPLETAR');
