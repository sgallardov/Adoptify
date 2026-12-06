// Opciones de la ficha del reporte: mismas claves y textos que reportConditions/reportBehaviors de
// map_service.dart (app) y ReportCondition/ReportBehavior de schemas/report.py (backend). Mantener iguales.
export const reportSizeLabels: Record<string, string> = {
  pequeño: 'Pequeño', mediano: 'Mediano', grande: 'Grande',
}

export const reportConditionLabels: Record<string, string> = {
  bien: 'Bien',
  desnutrido: 'Desnutrido',
  deshidratado: 'Deshidratado',
  herido: 'Herido',
  sangrando: 'Sangrando',
  cojea: 'Cojea',
  atropellado: 'Atropellado',
  no_se_mueve: 'No se puede mover',
  enfermo: 'Enfermo',
  problemas_piel: 'Sarna o problemas de piel',
  parasitos: 'Pulgas o garrapatas',
  problemas_ojos: 'Problemas en los ojos',
  prenada: 'Preñada',
  con_crias: 'Con crías',
  deplorable: 'Deplorable',
}

export const reportBehaviorLabels: Record<string, string> = {
  tranquilo: 'Tranquilo',
  amistoso: 'Amistoso, se deja tocar',
  jugueton: 'Juguetón',
  sigue_personas: 'Sigue a las personas',
  decaido: 'Decaído',
  asustado: 'Asustado',
  se_esconde: 'Se esconde',
  huye: 'Huye al acercarse',
  nervioso: 'Nervioso',
  desconfiado: 'Desconfiado',
  ruidoso: 'Ladra o maúlla mucho',
  protector: 'Protege a sus crías',
  agresivo: 'Agresivo',
}

// Traduce una lista de valores de la API a su texto en español; descarta los que no están en el diccionario
export function labelList(dictionary: Record<string, string>, values: string[]): string[] {
  return values.map(value => dictionary[value]).filter((label): label is string => Boolean(label))
}
