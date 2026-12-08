import { api } from './api'

export type FoundationApplicationInput = {
  foundation_name: string
  rut: string
  contact_name: string
  contact_email: string
  contact_phone: string
  commune: string
  address: string
  website: string
  description: string
}

// Pública, sin sesión: postular para registrar una fundación nueva (HU-AR)
export async function applyFoundation(payload: FoundationApplicationInput): Promise<void> {
  await api.post('/foundation-applications', { ...payload, website: payload.website.trim() || null })
}
