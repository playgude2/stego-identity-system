'use client'
import { useState } from 'react'

interface VerifyResult {
  verified: boolean
  reason?: string
  identity?: {
    name: string
    dob: string
    id: string
    nationality: string
    gender?: string
    address?: string
    phone?: string
    email?: string
    face_score: number
    issued_by: string
    expires: string
    avatar_style?: string
    is_avatar_credential?: boolean
  }
  checks: {
    lsb_decode?: boolean
    decrypt?: boolean
    signature?: boolean
    expiry?: boolean
    face_match?: boolean
    face_score?: number
    avatar_proof?: boolean
  }
  avatar_info?: {
    style: string
    backend: string
    has_selfie_digest: boolean
    has_avatar_digest: boolean
  }
}

export default function VerifyPage() {
  const [credFile, setCredFile] = useState<File | null>(null)
  const [liveFile, setLiveFile] = useState<File | null>(null)
  const [result, setResult] = useState<VerifyResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const verify = async () => {
    if (!credFile || !liveFile) return
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const form = new FormData()
      form.append('credential_image', credFile)
      form.append('live_face', liveFile)
      const resp = await fetch(
        `${process.env.NEXT_PUBLIC_VERIFIER_URL}/verify`,
        { method: 'POST', body: form }
      )
      if (!resp.ok) { setError(`Server error: ${resp.status}`); return }
      setResult(await resp.json())
    } catch (err) {
      setError(`Network error: ${err}`)
    } finally {
      setLoading(false)
    }
  }

  const CheckRow = ({ label, value }: { label: string; value?: boolean }) => (
    <div className="flex items-center justify-between py-2 border-b border-[var(--border-subtle)] last:border-0">
      <span className="text-[13px] text-[var(--text-secondary)]">{label}</span>
      <span className={`text-[12px] font-mono font-medium px-2 py-0.5 rounded-md ${
        value === true
          ? 'text-[var(--accent)] bg-[var(--accent)]/10'
          : value === false
          ? 'text-[var(--danger)] bg-[var(--danger)]/10'
          : 'text-[var(--text-muted)]'
      }`}>
        {value === true ? 'PASS' : value === false ? 'FAIL' : '\u2014'}
      </span>
    </div>
  )

  return (
    <div className="max-w-md mx-auto animate-fade-up">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight mb-2">Verify identity</h1>
        <p className="text-[14px] text-[var(--text-secondary)] leading-relaxed">
          Full biometric verification. Upload the credential image and a live photo
          to match the face against the stored embedding.
        </p>
      </div>

      {/* Upload cards */}
      <div className="space-y-3 mb-4">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5 animate-fade-up stagger-1">
          <label className="block">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest">
                01
              </span>
              <span className="text-[13px] font-medium text-[var(--text-secondary)]">Credential image</span>
            </div>
            <input
              type="file"
              accept="image/png"
              onChange={e => setCredFile(e.target.files?.[0] || null)}
              className="w-full text-sm border border-[var(--border)] rounded-xl p-3 bg-[var(--bg-input)]"
            />
          </label>
        </div>

        <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5 animate-fade-up stagger-2">
          <label className="block">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest">
                02
              </span>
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
      </div>

      <button
        onClick={verify}
        disabled={!credFile || !liveFile || loading}
        className="w-full bg-[var(--accent)] text-[#ffffff] rounded-xl py-3.5 text-sm font-semibold
                   btn-primary transition-all duration-200 hover:brightness-110 mb-5
                   disabled:opacity-30 disabled:cursor-not-allowed disabled:hover:brightness-100"
      >
        {loading ? 'Verifying...' : 'Verify identity'}
      </button>

      {error && (
        <div className="rounded-xl border border-[var(--danger)]/30 bg-[var(--danger)]/5 px-4 py-3 mb-4 animate-scale-in">
          <p className="text-[13px] text-[var(--danger)]">{error}</p>
        </div>
      )}

      {result && (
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
                  {result.verified ? 'Identity Verified' : 'Verification Failed'}
                </p>
                {!result.verified && result.reason && (
                  <p className="text-[12px] text-[var(--danger)]/70 mt-0.5 max-w-xs">{result.reason}</p>
                )}
              </div>
            </div>
          </div>

          {/* Identity */}
          {result.verified && result.identity && (
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5">
              <p className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest mb-3">Identity</p>
              <div className="space-y-2.5">
                {[
                  ['Name', result.identity.name],
                  ['Date of birth', result.identity.dob],
                  ['Government ID', result.identity.id],
                  ['Nationality', result.identity.nationality],
                  ['Gender', result.identity.gender],
                  ['Address', result.identity.address],
                  ['Phone', result.identity.phone],
                  ['Email', result.identity.email],
                  ['Expires', result.identity.expires],
                ].filter(([, v]) => v).map(([label, value]) => (
                  <div key={label as string} className="flex justify-between items-baseline">
                    <span className="text-[13px] text-[var(--text-muted)]">{label}</span>
                    <span className="text-[14px] font-medium text-[var(--text)]">{value || '\u2014'}</span>
                  </div>
                ))}
                {result.identity.is_avatar_credential && (
                  <div className="flex justify-between items-baseline">
                    <span className="text-[13px] text-[var(--text-muted)]">Avatar style</span>
                    <span className="text-[14px] font-medium text-[var(--text)]">{result.identity.avatar_style}</span>
                  </div>
                )}
              </div>

              {/* Face score */}
              {result.checks.face_score !== undefined && (
                <>
                  <div className="border-t border-[var(--border-subtle)] my-4" />
                  <div className="flex items-center justify-between">
                    <span className="text-[13px] text-[var(--text-muted)]">Face similarity</span>
                    <div className="flex items-center gap-3">
                      <div className="w-24 h-1.5 rounded-full bg-[var(--bg-input)] overflow-hidden">
                        <div
                          className="h-full rounded-full bg-[var(--accent)] transition-all duration-700"
                          style={{ width: `${Math.min(result.checks.face_score * 100, 100)}%` }}
                        />
                      </div>
                      <span className="text-[14px] font-mono font-medium text-[var(--accent)]">
                        {result.checks.face_score.toFixed(3)}
                      </span>
                    </div>
                  </div>
                </>
              )}
            </div>
          )}

          {/* Checks */}
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5">
            <p className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest mb-3">
              Verification checks
            </p>
            <CheckRow label="Credential found" value={result.checks.lsb_decode} />
            <CheckRow label="AES-256-GCM decryption" value={result.checks.decrypt} />
            <CheckRow label="Ed25519 signature" value={result.checks.signature} />
            <CheckRow label="Expiry check" value={result.checks.expiry} />
            <CheckRow label="FaceNet match" value={result.checks.face_match} />
            {result.checks.avatar_proof !== undefined && (
              <CheckRow label="Avatar style proof" value={result.checks.avatar_proof} />
            )}
          </div>
        </div>
      )}
    </div>
  )
}
