import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'
import Brand from '../components/Brand'
import ThemeToggle from '../components/ThemeToggle'
import Feedback from '../components/Feedback'
import { errorMessage } from '../services/api'
import { applyFoundation } from '../services/foundationApplications'
import { rutError } from '../services/rut'
import type { FoundationApplicationInput } from '../services/foundationApplications'

const inputClass = 'mt-2 w-full rounded-xl border border-base-200 bg-surface px-4 py-3 text-sm placeholder:text-base-400 hover:border-base-300'
const labelClass = 'block text-sm font-medium'

const EMPTY: FoundationApplicationInput = {
  foundation_name: '', rut: '', contact_name: '', contact_email: '', contact_phone: '',
  commune: '', address: '', website: '', description: '',
}

export default function ApplyFoundation() {
  const [form, setForm] = useState<FoundationApplicationInput>(EMPTY)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [sent, setSent] = useState(false)

  function update<K extends keyof FoundationApplicationInput>(key: K, value: string) {
    setForm(current => ({ ...current, [key]: value }))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const invalidRut = rutError(form.rut)
    if (invalidRut) {
      setError(invalidRut)
      return
    }
    setError(null)
    setSubmitting(true)
    try {
      await applyFoundation(form)
      setSent(true)
    } catch (err) {
      setError(errorMessage(err, 'No pudimos enviar tu postulación. Inténtalo nuevamente.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="relative flex min-h-screen flex-col items-center justify-center px-4 py-10">
      <div className="absolute right-4 top-4"><ThemeToggle /></div>
      <div className="mb-8"><Brand to="/login" /></div>

      <section className="w-full max-w-lg rounded-3xl border border-base-200 bg-surface p-6 sm:p-8" aria-labelledby="apply-title">
        {sent ? (
          <>
            <Feedback kind="success" title="Postulación recibida" description="Un administrador la revisará y te avisaremos por correo cuando se resuelva. Mientras tanto no puedes entrar al portal." />
            <Link to="/login" className="button-secondary mt-6 w-full">Volver al login</Link>
          </>
        ) : (
          <>
            <h1 id="apply-title" className="text-2xl font-bold tracking-tight">Postula tu fundación</h1>
            <p className="mt-2 text-sm text-base-500">
              Completa estos datos y un administrador revisará tu postulación para darte acceso al portal de fundaciones.
            </p>

            <form onSubmit={handleSubmit} className="mt-7 space-y-5">
              <label className={labelClass}>Nombre de la fundación
                <input className={inputClass} value={form.foundation_name} onChange={e => update('foundation_name', e.target.value)} required maxLength={255} />
              </label>
              <label className={labelClass}>RUT de la fundación
                <input className={inputClass} value={form.rut} onChange={e => update('rut', e.target.value)} required placeholder="76.123.456-0" />
              </label>
              <div className="grid gap-5 sm:grid-cols-2">
                <label className={labelClass}>Nombre del responsable
                  <input className={inputClass} value={form.contact_name} onChange={e => update('contact_name', e.target.value)} required maxLength={255} />
                </label>
                <label className={labelClass}>Correo de contacto
                  <input className={inputClass} type="email" value={form.contact_email} onChange={e => update('contact_email', e.target.value)} required placeholder="contacto@fundacion.cl" />
                </label>
              </div>
              <div className="grid gap-5 sm:grid-cols-2">
                <label className={labelClass}>Teléfono de contacto
                  <input className={inputClass} value={form.contact_phone} onChange={e => update('contact_phone', e.target.value)} required placeholder="+56 9 1234 5678" />
                </label>
                <label className={labelClass}>Comuna
                  <input className={inputClass} value={form.commune} onChange={e => update('commune', e.target.value)} required maxLength={100} />
                </label>
              </div>
              <label className={labelClass}>Dirección
                <input className={inputClass} value={form.address} onChange={e => update('address', e.target.value)} required maxLength={255} />
              </label>
              <label className={labelClass}>Redes sociales o sitio web <span className="text-base-400">(opcional)</span>
                <input className={inputClass} value={form.website} onChange={e => update('website', e.target.value)} placeholder="https://" maxLength={255} />
              </label>
              <label className={labelClass}>Descripción
                <textarea className={`${inputClass} min-h-28 resize-y`} value={form.description} onChange={e => update('description', e.target.value)} required minLength={20} maxLength={1000}
                  placeholder="Cuéntanos quiénes son, a qué animales ayudan y desde cuándo." />
              </label>

              {error && <Feedback kind="error" title={error} compact />}
              {submitting && <Feedback kind="loading" title="Enviando…" compact />}

              <button type="submit" disabled={submitting} className="button-primary w-full">Enviar postulación</button>
            </form>

            <p className="mt-6 border-t border-base-100 pt-6 text-center text-sm text-base-500">
              <Link to="/login" className="font-medium text-brand-600 hover:text-brand-700">Volver al login</Link>
            </p>
          </>
        )}
      </section>
    </main>
  )
}
