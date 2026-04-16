'use client'
import { useState } from 'react'

// ---------------------------------------------------------------------------
// Preset scenarios
// ---------------------------------------------------------------------------

const SCENARIOS = [
  {
    id: 'airport',
    name: 'Airport Check-in',
    description: 'Verify traveler identity for boarding',
    fields: ['name', 'nationality', 'id_number'],
    icon: (
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M17.8 19.2L16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/>
      </svg>
    ),
  },
  {
    id: 'bar',
    name: 'Bar / Age Check',
    description: 'Verify legal drinking age only',
    fields: ['age_over_18'],
    icon: (
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M8 2h8l-4 9V22M4 2h16M12 11h0"/>
        <path d="M9 22h6"/>
      </svg>
    ),
  },
  {
    id: 'hotel',
    name: 'Hotel Check-in',
    description: 'Guest registration requirements',
    fields: ['name', 'nationality', 'date_of_birth', 'phone'],
    icon: (
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M3 21h18M3 7v14M21 7v14M6 11h4v4H6zM14 11h4v4h-4zM10 3l2-1 2 1M12 2v5"/>
        <path d="M10 21v-4h4v4"/>
      </svg>
    ),
  },
  {
    id: 'kyc',
    name: 'KYC Verification',
    description: 'Full identity + biometric check',
    fields: ['name', 'date_of_birth', 'id_number', 'nationality', 'gender', 'address', 'phone', 'email', 'face_match'],
    icon: (
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
        <path d="M9 12l2 2 4-4"/>
      </svg>
    ),
  },
  {
    id: 'border',
    name: 'Border Control',
    description: 'Identity + biometric for border crossing',
    fields: ['name', 'nationality', 'id_number', 'face_match'],
    icon: (
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <rect x="2" y="4" width="20" height="16" rx="2"/>
        <path d="M2 10h20"/>
        <circle cx="12" cy="15" r="2"/>
      </svg>
    ),
  },
  {
    id: 'custom',
    name: 'Custom',
    description: 'Select fields manually',
    fields: [],
    icon: (
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <line x1="4" y1="6" x2="20" y2="6"/><line x1="4" y1="12" x2="14" y2="12"/><line x1="4" y1="18" x2="9" y2="18"/>
      </svg>
    ),
  },
]

const ALL_FIELDS = [
  { id: 'name', label: 'Full name' },
  { id: 'date_of_birth', label: 'Date of birth' },
  { id: 'id_number', label: 'Government ID' },
  { id: 'nationality', label: 'Nationality' },
  { id: 'gender', label: 'Gender' },
  { id: 'address', label: 'Address' },
  { id: 'phone', label: 'Phone' },
  { id: 'email', label: 'Email' },
  { id: 'age_over_18', label: 'Age 18+', derived: true },
  { id: 'age_over_21', label: 'Age 21+', derived: true },
  { id: 'face_match', label: 'Face match', biometric: true },
]

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface ProveResult {
  verified: boolean
  signature_valid?: boolean
  expired?: boolean
  disclosed: Record<string, unknown>
  checks: Record<string, boolean | number>
  proof_request_id: string
  requested_fields: string[]
  reason?: string
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export default function RequestPage() {
  const [step, setStep] = useState<1 | 2 | 3>(1)
  const [scenario, setScenario] = useState<string>('')
  const [selectedFields, setSelectedFields] = useState<Set<string>>(new Set())
  const [credFile, setCredFile] = useState<File | null>(null)
  const [liveFile, setLiveFile] = useState<File | null>(null)
  const [result, setResult] = useState<ProveResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const needsFace = selectedFields.has('face_match')

  const pickScenario = (s: typeof SCENARIOS[number]) => {
    setScenario(s.id)
    if (s.id === 'custom') {
      setSelectedFields(new Set())
    } else {
      setSelectedFields(new Set(s.fields))
    }
  }

  const toggleField = (id: string) => {
    setSelectedFields(prev => {
      const next = new Set(prev)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })
    if (scenario !== 'custom') setScenario('custom')
  }

  const prove = async () => {
    if (!credFile) return
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const form = new FormData()
      form.append('credential_image', credFile)
      form.append('requested_fields', JSON.stringify(Array.from(selectedFields)))
      if (liveFile) form.append('live_face', liveFile)

      const resp = await fetch(
        `${process.env.NEXT_PUBLIC_VERIFIER_URL}/prove`,
        { method: 'POST', body: form }
      )
      if (!resp.ok) {
        const data = await resp.json().catch(() => null)
        setError(data?.detail || `Server error: ${resp.status}`)
        return
      }
      setResult(await resp.json())
      setStep(3)
    } catch (err) {
      setError(`Network error: ${err}`)
    } finally {
      setLoading(false)
    }
  }

  const reset = () => {
    setStep(1)
    setScenario('')
    setSelectedFields(new Set())
    setCredFile(null)
    setLiveFile(null)
    setResult(null)
    setError(null)
  }

  // ---------------------------------------------------------------------------
  // Shared components
  // ---------------------------------------------------------------------------

  const CheckRow = ({ label, value }: { label: string; value?: boolean }) => (
    <div className="flex items-center justify-between py-2 border-b border-[var(--border-subtle)] last:border-0">
      <span className="text-[13px] text-[var(--text-secondary)]">{label}</span>
      <span className={`text-[12px] font-mono font-medium px-2 py-0.5 rounded-md ${
        value === true ? 'text-[var(--accent)] bg-[var(--accent)]/10'
          : value === false ? 'text-[var(--danger)] bg-[var(--danger)]/10'
          : 'text-[var(--text-muted)]'
      }`}>
        {value === true ? 'PASS' : value === false ? 'FAIL' : '\u2014'}
      </span>
    </div>
  )

  const StepDot = ({ n, label }: { n: number; label: string }) => {
    const active = step >= n
    return (
      <div className="flex items-center gap-2">
        <div className={`w-6 h-6 rounded-full flex items-center justify-center text-[11px] font-mono font-medium
          ${active ? 'bg-[var(--accent)] text-[#ffffff]' : 'bg-[var(--bg-elevated)] text-[var(--text-muted)]'}`}>
          {n}
        </div>
        <span className={`text-[12px] ${active ? 'text-[var(--text)]' : 'text-[var(--text-muted)]'}`}>{label}</span>
      </div>
    )
  }

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------

  return (
    <div className="max-w-2xl mx-auto animate-fade-up">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight mb-2">Request proof</h1>
        <p className="text-[14px] text-[var(--text-secondary)] leading-relaxed">
          Selective disclosure &mdash; choose a verification scenario and request only the fields you need.
          The holder&rsquo;s credential is verified cryptographically, but only selected data is revealed.
        </p>
      </div>

      {/* Step indicator */}
      <div className="flex items-center gap-6 mb-8">
        <StepDot n={1} label="Scenario" />
        <div className={`flex-1 h-px ${step >= 2 ? 'bg-[var(--accent)]' : 'bg-[var(--border)]'}`} />
        <StepDot n={2} label="Credential" />
        <div className={`flex-1 h-px ${step >= 3 ? 'bg-[var(--accent)]' : 'bg-[var(--border)]'}`} />
        <StepDot n={3} label="Results" />
      </div>

      {/* ================================================================= */}
      {/* STEP 1 — Scenario selection                                       */}
      {/* ================================================================= */}
      {step === 1 && (
        <div className="animate-fade-up">
          {/* Scenario grid */}
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 mb-6">
            {SCENARIOS.map(s => (
              <button
                key={s.id}
                type="button"
                onClick={() => pickScenario(s)}
                className={`text-left rounded-2xl border p-4 transition-all duration-200 ${
                  scenario === s.id
                    ? 'border-[var(--accent)] bg-[var(--accent)]/5 shadow-[0_0_16px_rgba(52,211,153,0.08)]'
                    : 'border-[var(--border)] bg-[var(--bg-card)] hover:border-[var(--text-muted)]'
                }`}
              >
                <div className={`w-9 h-9 rounded-lg flex items-center justify-center mb-3 ${
                  scenario === s.id ? 'bg-[var(--accent)]/15 text-[var(--accent)]' : 'bg-[var(--bg-elevated)] text-[var(--text-muted)]'
                }`}>
                  {s.icon}
                </div>
                <p className={`text-[14px] font-semibold mb-0.5 ${
                  scenario === s.id ? 'text-[var(--text)]' : 'text-[var(--text)]'
                }`}>{s.name}</p>
                <p className="text-[12px] text-[var(--text-muted)] leading-relaxed">{s.description}</p>
                {s.fields.length > 0 && (
                  <div className="flex flex-wrap gap-1 mt-2.5">
                    {s.fields.map(f => (
                      <span key={f} className="text-[10px] font-mono px-1.5 py-0.5 rounded-md
                                               bg-[var(--bg-elevated)] text-[var(--text-muted)]">
                        {f.replace('_', ' ')}
                      </span>
                    ))}
                  </div>
                )}
              </button>
            ))}
          </div>

          {/* Field toggles */}
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5 mb-4">
            <div className="flex items-center justify-between mb-3">
              <p className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest">
                Requested fields
              </p>
              <span className="text-[12px] font-mono text-[var(--accent)]">
                {selectedFields.size} selected
              </span>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {ALL_FIELDS.map(f => (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => toggleField(f.id)}
                  className={`rounded-xl border px-3 py-2.5 text-left transition-all duration-200 ${
                    selectedFields.has(f.id)
                      ? 'border-[var(--accent)] bg-[var(--accent)]/5'
                      : 'border-[var(--border)] hover:border-[var(--text-muted)]'
                  }`}
                >
                  <span className={`text-[13px] block ${
                    selectedFields.has(f.id) ? 'text-[var(--text)] font-medium' : 'text-[var(--text-secondary)]'
                  }`}>{f.label}</span>
                  {(f as { derived?: boolean }).derived && (
                    <span className="text-[10px] text-[var(--text-muted)] font-mono">Derived</span>
                  )}
                  {(f as { biometric?: boolean }).biometric && (
                    <span className="text-[10px] text-[var(--warning)] font-mono">Biometric</span>
                  )}
                </button>
              ))}
            </div>
          </div>

          {/* Privacy notice */}
          <div className="flex items-start gap-2 rounded-xl bg-[var(--accent)]/5 border border-[var(--accent)]/20 px-4 py-3 mb-5">
            <svg className="w-4 h-4 mt-0.5 shrink-0 text-[var(--accent)]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>
            </svg>
            <p className="text-[12px] text-[var(--accent)]/80 leading-relaxed">
              Only selected fields will be disclosed. The full credential is cryptographically verified internally
              but only the requested attributes are returned to the verifier.
            </p>
          </div>

          <button
            onClick={() => setStep(2)}
            disabled={selectedFields.size === 0}
            className="w-full bg-[var(--accent)] text-[#ffffff] rounded-xl py-3.5 text-sm font-semibold
                       btn-primary transition-all duration-200 hover:brightness-110
                       disabled:opacity-30 disabled:cursor-not-allowed"
          >
            Continue to credential upload
          </button>
        </div>
      )}

      {/* ================================================================= */}
      {/* STEP 2 — Upload credential                                        */}
      {/* ================================================================= */}
      {step === 2 && (
        <div className="animate-fade-up">
          {/* Summary of what we're requesting */}
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5 mb-4">
            <p className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest mb-2">
              Requesting
            </p>
            <div className="flex flex-wrap gap-1.5">
              {Array.from(selectedFields).map(f => (
                <span key={f} className="text-[11px] font-mono px-2 py-1 rounded-lg
                                         bg-[var(--accent)]/10 text-[var(--accent)]">
                  {f.replace('_', ' ')}
                </span>
              ))}
            </div>
          </div>

          {/* File uploads */}
          <div className="space-y-3 mb-4">
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5">
              <label className="block">
                <div className="flex items-center gap-2 mb-2">
                  <span className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest">01</span>
                  <span className="text-[13px] font-medium text-[var(--text-secondary)]">Credential image</span>
                </div>
                <input
                  type="file"
                  accept="image/png"
                  capture="environment"
                  onChange={e => setCredFile(e.target.files?.[0] || null)}
                  className="w-full text-sm border border-[var(--border)] rounded-xl p-3 bg-[var(--bg-input)]"
                />
              </label>
            </div>

            {needsFace && (
              <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5 animate-scale-in">
                <label className="block">
                  <div className="flex items-center gap-2 mb-2">
                    <span className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest">02</span>
                    <span className="text-[13px] font-medium text-[var(--text-secondary)]">Live face photo</span>
                  </div>
                  <input
                    type="file"
                    accept="image/*"
                    capture="user"
                    onChange={e => setLiveFile(e.target.files?.[0] || null)}
                    className="w-full text-sm border border-[var(--border)] rounded-xl p-3 bg-[var(--bg-input)]"
                  />
                </label>
              </div>
            )}
          </div>

          {error && (
            <div className="rounded-xl border border-[var(--danger)]/30 bg-[var(--danger)]/5 px-4 py-3 mb-4 animate-scale-in">
              <p className="text-[13px] text-[var(--danger)]">{error}</p>
            </div>
          )}

          <div className="flex gap-3">
            <button
              onClick={() => { setStep(1); setError(null) }}
              className="px-5 py-3.5 rounded-xl border border-[var(--border)] text-sm text-[var(--text-secondary)]
                         hover:border-[var(--text-muted)] transition-all duration-200"
            >
              Back
            </button>
            <button
              onClick={prove}
              disabled={!credFile || (needsFace && !liveFile) || loading}
              className="flex-1 bg-[var(--accent)] text-[#ffffff] rounded-xl py-3.5 text-sm font-semibold
                         btn-primary transition-all duration-200 hover:brightness-110
                         disabled:opacity-30 disabled:cursor-not-allowed"
            >
              {loading ? 'Verifying proof...' : 'Verify proof'}
            </button>
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* STEP 3 — Results                                                  */}
      {/* ================================================================= */}
      {step === 3 && result && (
        <div className="space-y-3 animate-scale-in">
          {/* Status banner */}
          <div className={`rounded-2xl border p-5 ${
            result.verified
              ? 'border-[var(--accent)]/30 bg-[var(--accent)]/5 glow-accent'
              : 'border-[var(--danger)]/30 bg-[var(--danger)]/5 glow-danger'
          }`}>
            <div className="flex items-center gap-3">
              <div className={`w-10 h-10 rounded-full flex items-center justify-center ${
                result.verified ? 'bg-[var(--accent)]/20' : 'bg-[var(--danger)]/20'
              }`}>
                {result.verified ? (
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M20 6L9 17l-5-5"/>
                  </svg>
                ) : (
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--danger)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M18 6L6 18M6 6l12 12"/>
                  </svg>
                )}
              </div>
              <div>
                <p className={`text-[16px] font-bold ${result.verified ? 'text-[var(--accent)]' : 'text-[var(--danger)]'}`}>
                  {result.verified ? 'Proof Verified' : 'Proof Failed'}
                </p>
                {!result.verified && result.reason && (
                  <p className="text-[12px] text-[var(--danger)]/70 mt-0.5">{result.reason}</p>
                )}
              </div>
            </div>
          </div>

          {/* Disclosed fields */}
          {result.verified && Object.keys(result.disclosed).length > 0 && (
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5">
              <p className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest mb-3">
                Disclosed attributes
              </p>
              <div className="space-y-2.5">
                {Object.entries(result.disclosed).map(([key, value]) => {
                  if (key === 'face_score') return null
                  const isBool = typeof value === 'boolean'
                  return (
                    <div key={key} className="flex items-center justify-between">
                      <span className="text-[13px] text-[var(--text-muted)]">{key.replace(/_/g, ' ')}</span>
                      {isBool ? (
                        <span className={`text-[12px] font-mono font-medium px-2 py-0.5 rounded-md ${
                          value ? 'text-[var(--accent)] bg-[var(--accent)]/10' : 'text-[var(--danger)] bg-[var(--danger)]/10'
                        }`}>
                          {value ? 'YES' : 'NO'}
                        </span>
                      ) : (
                        <span className="text-[14px] font-medium text-[var(--text)]">{String(value)}</span>
                      )}
                    </div>
                  )
                })}
                {/* Face score bar */}
                {result.disclosed.face_score != null && (
                  <div className="flex items-center justify-between pt-1">
                    <span className="text-[13px] text-[var(--text-muted)]">face similarity</span>
                    <div className="flex items-center gap-3">
                      <div className="w-24 h-1.5 rounded-full bg-[var(--bg-input)] overflow-hidden">
                        <div
                          className="h-full rounded-full bg-[var(--accent)] transition-all duration-700"
                          style={{ width: `${Math.min(Number(result.disclosed.face_score) * 100, 100)}%` }}
                        />
                      </div>
                      <span className="text-[14px] font-mono font-medium text-[var(--accent)]">
                        {Number(result.disclosed.face_score).toFixed(3)}
                      </span>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Verification checks */}
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5">
            <p className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest mb-3">
              Verification checks
            </p>
            <CheckRow label="Credential found" value={result.checks.lsb_decode as boolean} />
            <CheckRow label="AES-256-GCM decryption" value={result.checks.decrypt as boolean} />
            <CheckRow label="Ed25519 signature" value={result.checks.signature as boolean} />
            <CheckRow label="Expiry check" value={result.checks.expiry as boolean} />
            {result.checks.face_match !== undefined && (
              <CheckRow label="FaceNet match" value={result.checks.face_match as boolean} />
            )}
          </div>

          {/* Proof ID */}
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] px-5 py-3">
            <div className="flex items-center justify-between">
              <span className="text-[12px] text-[var(--text-muted)]">Proof request ID</span>
              <span className="text-[11px] font-mono text-[var(--text-secondary)]">{result.proof_request_id}</span>
            </div>
          </div>

          <button
            onClick={reset}
            className="w-full border border-[var(--border)] rounded-xl py-3.5 text-sm text-[var(--text-secondary)]
                       hover:border-[var(--text-muted)] hover:text-[var(--text)] transition-all duration-200"
          >
            New request
          </button>
        </div>
      )}
    </div>
  )
}
