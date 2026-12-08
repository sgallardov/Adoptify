import { api } from './api'
import { statuses } from './animalStatus'
import type { AnimalStatus } from '../data/demo'
import { cleanReason } from './adminDeletion'
import type { AccountRole } from './adminDeletion'

// Vista de administración (HU-AD). Nunca llega el RUT: solo si la fundación está verificada.
export type AdminFoundation = {
  id: number; name: string; commune: string | null; is_verified: boolean
  animals_count: number; applications_count: number; conversations_count: number
}
export type AdminFoundationPage = { items: AdminFoundation[]; total: number; page: number; page_size: number }

export type AdminAnimal = {
  id: number; name: string; species: string; breed: string | null; gender: string; size: string; status: string
  age_months: number | null; photo_url: string | null
  keeping_place_type: 'refugio' | 'hogar_temporal' | null; keeping_place_address: string | null
  latitude: number | null; longitude: number | null
}

export type AdminConversation = {
  id: number; user_name: string; created_at: string; last_message_at: string | null; messages_count: number; closed: boolean
}

export type AdminMessage = { id: number; body: string; created_at: string; from_foundation: boolean; kind: string }
export type AdminConversationDetail = {
  id: number; foundation_id: number; foundation_name: string; user_name: string; closed: boolean
  messages: AdminMessage[]; truncated: boolean
}

export type FoundationApplicationStatus = 'pending' | 'approved' | 'rejected'
export type FoundationApplication = {
  id: number; foundation_name: string; rut: string; contact_name: string; contact_email: string; contact_phone: string
  commune: string; address: string; website: string | null; description: string
  status: FoundationApplicationStatus; rejection_reason: string | null; decided_at: string | null; created_at: string
}

export async function fetchFoundationApplications(status: FoundationApplicationStatus | '', signal?: AbortSignal): Promise<FoundationApplication[]> {
  const params = status ? { status } : undefined
  return (await api.get<FoundationApplication[]>('/admin/foundation-applications', { params, signal })).data
}

export async function fetchFoundationApplication(id: number, signal?: AbortSignal): Promise<FoundationApplication> {
  return (await api.get<FoundationApplication>(`/admin/foundation-applications/${id}`, { signal })).data
}

export async function approveFoundationApplication(id: number): Promise<FoundationApplication> {
  return (await api.post<FoundationApplication>(`/admin/foundation-applications/${id}/approve`)).data
}

export async function rejectFoundationApplication(id: number, reason: string): Promise<FoundationApplication> {
  return (await api.post<FoundationApplication>(`/admin/foundation-applications/${id}/reject`, { reason })).data
}

export const PAGE_SIZE = 10

export async function fetchAdminFoundations(search: string, page: number, signal?: AbortSignal): Promise<AdminFoundationPage> {
  const params = { search: search.trim() || undefined, page, page_size: PAGE_SIZE }
  return (await api.get<AdminFoundationPage>('/admin/foundations', { params, signal })).data
}

export async function fetchAdminFoundation(id: number, signal?: AbortSignal): Promise<AdminFoundation> {
  return (await api.get<AdminFoundation>(`/admin/foundations/${id}`, { signal })).data
}

export async function fetchAdminAnimals(id: number, signal?: AbortSignal): Promise<AdminAnimal[]> {
  return (await api.get<AdminAnimal[]>(`/admin/foundations/${id}/animals`, { signal })).data
}

export async function fetchAdminConversations(id: number, signal?: AbortSignal): Promise<AdminConversation[]> {
  return (await api.get<AdminConversation[]>(`/admin/foundations/${id}/conversations`, { signal })).data
}

// Pedir los mensajes deja un registro de auditoría en el servidor (quién, cuándo y cuál conversación)
export async function fetchAdminConversation(id: number, signal?: AbortSignal): Promise<AdminConversationDetail> {
  return (await api.get<AdminConversationDetail>(`/admin/conversations/${id}/messages`, { signal })).data
}

// Cuentas de la plataforma (sin RUT ni contraseña). is_self: la del administrador que consulta, que no se puede eliminar
export type AdminUser = {
  id: number; full_name: string; email: string; role: AccountRole
  foundation_id: number | null; foundation_name: string | null; created_at: string; is_self: boolean
}
export type AdminUserPage = { items: AdminUser[]; total: number; page: number; page_size: number }

export async function fetchAdminUsers(search: string, role: AccountRole | '', page: number, signal?: AbortSignal): Promise<AdminUserPage> {
  const params = { search: search.trim() || undefined, role: role || undefined, page, page_size: PAGE_SIZE }
  return (await api.get<AdminUserPage>('/admin/users', { params, signal })).data
}

// Borrado definitivo, con motivo para la auditoría (misma lógica que cuando la persona elimina su cuenta en la app)
export async function deleteAdminUser(id: number, reason: string): Promise<void> {
  await api.delete(`/admin/users/${id}`, { data: { reason: cleanReason(reason) } })
}

// Borra la fundación y todo lo suyo: cuentas, animales, chats, postulaciones y socios. Sus reportes tomados se liberan.
export async function deleteAdminFoundation(id: number, reason: string): Promise<void> {
  await api.delete(`/admin/foundations/${id}`, { data: { reason: cleanReason(reason) } })
}

export const keepingPlaceLabels = { refugio: 'Refugio', hogar_temporal: 'Hogar temporal' } as const

export function animalStatusLabel(status: string): string {
  return statuses[status as AnimalStatus] ?? status
}

const dateTime = new Intl.DateTimeFormat('es-CL', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })
export const formatDateTime = (value: string) => dateTime.format(new Date(value))
