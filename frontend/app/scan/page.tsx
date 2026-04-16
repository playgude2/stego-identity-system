'use client'
import { useState, useRef, useEffect, useCallback } from 'react'
import Webcam from 'react-webcam'

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface ScanResult {
  has_credential: boolean
  error?: string
  signature_valid?: boolean
  expired?: boolean
  expiry_reason?: string
  name?: string
  dob?: string
  id_number?: string
  nationality?: string
  gender?: string
  address?: string
  phone?: string
  email?: string
  issued_by?: string
  issued_at?: string
  expires?: string
  has_face_embed?: boolean
  is_avatar_credential?: boolean
  avatar_style?: string
  avatar_backend?: string
}

interface QRResult {
  verified: boolean
  source: string
  issuer: string
  holder: string
  issued: string
  expires: string
  expired: boolean
  identity: Record<string, string>
  has_biometric: boolean
  avatar_style?: string
  signature_preview: string
  reason?: string
}

type InputMode = null | 'qr' | 'upload'

// ---------------------------------------------------------------------------
// QR Scanner component (uses html5-qrcode)
// ---------------------------------------------------------------------------

function QRScanner({ onScan, onError }: { onScan: (data: string) => void; onError?: (err: string) => void }) {
  const scannerRef = useRef<HTMLDivElement>(null)
  const html5QrRef = useRef<any>(null)
  const [started, setStarted] = useState(false)

  useEffect(() => {
    let mounted = true

    const startScanner = async () => {
      try {
        const { Html5Qrcode } = await import('html5-qrcode')
        if (!mounted || !scannerRef.current) return

        const scanner = new Html5Qrcode('qr-reader')
        html5QrRef.current = scanner

        await scanner.start(
          { facingMode: 'environment' },
          {
            fps: 10,
            qrbox: { width: 280, height: 280 },
            aspectRatio: 1.0,
          },
          (decodedText: string) => {
            onScan(decodedText)
          },
          () => {}
        )
        if (mounted) setStarted(true)
      } catch (err) {
        if (onError) onError(String(err))
      }
    }

    startScanner()

    return () => {
      mounted = false
      if (html5QrRef.current) {
        html5QrRef.current.stop().catch(() => {})
      }
    }
  }, [onScan, onError])

  return (
    <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] overflow-hidden">
      <div id="qr-reader" ref={scannerRef} className="w-full" />
      {!started && (
        <div className="flex items-center justify-center py-16">
          <div className="text-center">
            <div className="w-8 h-8 border-2 border-[var(--accent)] border-t-transparent rounded-full animate-spin mx-auto mb-3" />
            <p className="text-[13px] text-[var(--text-muted)]">Starting camera...</p>
          </div>
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export default function ScanPage() {
  const [inputMode, setInputMode] = useState<InputMode>(null)
  const [credFile, setCredFile] = useState<File | null>(null)
  const [result, setResult] = useState<ScanResult | null>(null)
  const [qrResult, setQrResult] = useState<QRResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [scannerActive, setScannerActive] = useState(true)

  const handleQRScan = useCallback(async (data: string) => {
    if (!scannerActive) return
    setScannerActive(false)
    setLoading(true)
    setError(null)
    try {
      const resp = await fetch(
        `${process.env.NEXT_PUBLIC_VERIFIER_URL}/verify-qr`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ qr_data: data }),
        }
      )
      if (!resp.ok) {
        const err = await resp.json().catch(() => null)
        setError(err?.detail || `Server error: ${resp.status}`)
        setScannerActive(true)
        return
      }
      setQrResult(await resp.json())
    } catch (err) {
      setError(`Network error: ${err}`)
      setScannerActive(true)
    } finally {
      setLoading(false)
    }
  }, [scannerActive])

  const scanFile = async () => {
    if (!credFile) return
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const form = new FormData()
      form.append('credential_image', credFile)
      const resp = await fetch(
        `${process.env.NEXT_PUBLIC_VERIFIER_URL}/check`,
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

  const reset = () => {
    setInputMode(null)
    setCredFile(null)
    setResult(null)
    setQrResult(null)
    setError(null)
    setScannerActive(true)
  }

  const isValid = result?.has_credential && result?.signature_valid && !result?.expired
  const hasResult = result || qrResult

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

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------

  return (
    <div className="max-w-md mx-auto animate-fade-up">
      <div className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight mb-2">Scan credential</h1>
        <p className="text-[14px] text-[var(--text-secondary)] leading-relaxed">
          Scan the QR code on a credential image or upload the file directly for full verification.
        </p>
      </div>

      {/* ============================================================= */}
      {/* MODE SELECTOR                                                  */}
      {/* ============================================================= */}
      {inputMode === null && !hasResult && (
        <div className="grid grid-cols-2 gap-3 animate-fade-up">
          <button type="button" onClick={() => setInputMode('qr')}
            className="group text-left rounded-2xl border border-[var(--border)] bg-[var(--bg-card)]
                       p-5 transition-all duration-200 hover:border-[var(--accent)]">
            <div className="w-10 h-10 rounded-xl bg-[var(--accent)]/10 flex items-center justify-center mb-3
                          group-hover:bg-[var(--accent)]/20 transition-colors">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <rect x="2" y="2" width="7" height="7"/><rect x="15" y="2" width="7" height="7"/>
                <rect x="2" y="15" width="7" height="7"/><rect x="15" y="15" width="4" height="4"/>
                <line x1="22" y1="15" x2="22" y2="22"/><line x1="15" y1="22" x2="22" y2="22"/>
              </svg>
            </div>
            <p className="text-[15px] font-semibold mb-1">Scan QR code</p>
            <p className="text-[12px] text-[var(--text-muted)] leading-relaxed">
              Point camera at the credential to instantly verify via QR
            </p>
          </button>

          <button type="button" onClick={() => setInputMode('upload')}
            className="group text-left rounded-2xl border border-[var(--border)] bg-[var(--bg-card)]
                       p-5 transition-all duration-200 hover:border-[var(--accent)]">
            <div className="w-10 h-10 rounded-xl bg-[var(--accent)]/10 flex items-center justify-center mb-3
                          group-hover:bg-[var(--accent)]/20 transition-colors">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                <polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>
              </svg>
            </div>
            <p className="text-[15px] font-semibold mb-1">Upload file</p>
            <p className="text-[12px] text-[var(--text-muted)] leading-relaxed">
              Upload the PNG for full LSB extraction and verification
            </p>
          </button>
        </div>
      )}

      {/* ============================================================= */}
      {/* QR SCANNER MODE                                                */}
      {/* ============================================================= */}
      {inputMode === 'qr' && !qrResult && (
        <div className="animate-fade-up">
          <button type="button" onClick={reset}
            className="text-[12px] text-[var(--text-muted)] hover:text-[var(--accent)] mb-4 transition-colors">
            &larr; Change method
          </button>

          <QRScanner onScan={handleQRScan} onError={(e) => setError(e)} />

          {loading && (
            <div className="mt-4 flex items-center justify-center gap-2">
              <div className="w-4 h-4 border-2 border-[var(--accent)] border-t-transparent rounded-full animate-spin" />
              <span className="text-[13px] text-[var(--text-secondary)]">Verifying...</span>
            </div>
          )}

          {error && (
            <div className="mt-4 rounded-xl border border-[var(--danger)]/30 bg-[var(--danger)]/5 px-4 py-3 animate-scale-in">
              <p className="text-[13px] text-[var(--danger)]">{error}</p>
            </div>
          )}

          <div className="mt-4 flex items-start gap-2 rounded-xl bg-[var(--accent)]/5 border border-[var(--accent)]/20 px-3 py-2.5">
            <svg className="w-3.5 h-3.5 mt-0.5 shrink-0 text-[var(--accent)]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>
            </svg>
            <p className="text-[12px] text-[var(--accent)]/80 leading-relaxed">
              Point the camera at the QR code on the credential image. Verification happens instantly when detected.
            </p>
          </div>
        </div>
      )}

      {/* ============================================================= */}
      {/* UPLOAD MODE                                                    */}
      {/* ============================================================= */}
      {inputMode === 'upload' && !result && (
        <div className="animate-fade-up">
          <button type="button" onClick={reset}
            className="text-[12px] text-[var(--text-muted)] hover:text-[var(--accent)] mb-4 transition-colors">
            &larr; Change method
          </button>

          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5 mb-4">
            <label className="block">
              <span className="text-[12px] font-mono text-[var(--text-muted)] uppercase tracking-widest block mb-2">
                Credential image
              </span>
              <input type="file" accept="image/png"
                onChange={e => setCredFile(e.target.files?.[0] || null)}
                className="w-full text-sm border border-[var(--border)] rounded-xl p-3 bg-[var(--bg-input)]" />
            </label>
          </div>

          <button onClick={scanFile} disabled={!credFile || loading}
            className="w-full bg-[var(--accent)] text-[#ffffff] rounded-xl py-3.5 text-sm font-semibold
                       btn-primary transition-all duration-200 hover:brightness-110 mb-5
                       disabled:opacity-30 disabled:cursor-not-allowed disabled:hover:brightness-100">
            {loading ? 'Scanning...' : 'Scan credential'}
          </button>

          {error && (
            <div className="rounded-xl border border-[var(--danger)]/30 bg-[var(--danger)]/5 px-4 py-3 mb-4 animate-scale-in">
              <p className="text-[13px] text-[var(--danger)]">{error}</p>
            </div>
          )}
        </div>
      )}

      {/* ============================================================= */}
      {/* QR SCAN RESULT                                                 */}
      {/* ============================================================= */}
      {qrResult && (
        <div className="space-y-3 animate-scale-in">
          {/* Status banner */}
          <div className={`rounded-2xl border p-5 ${
            qrResult.verified
              ? 'border-[var(--accent)]/30 bg-[var(--accent)]/5 glow-accent'
              : 'border-[var(--danger)]/30 bg-[var(--danger)]/5 glow-danger'
          }`}>
            <div className="flex items-center gap-3">
              <div className={`w-10 h-10 rounded-full flex items-center justify-center ${
                qrResult.verified ? 'bg-[var(--accent)]/20' : 'bg-[var(--danger)]/20'
              }`}>
                {qrResult.verified ? (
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
                <p className={`text-[16px] font-bold ${qrResult.verified ? 'text-[var(--accent)]' : 'text-[var(--danger)]'}`}>
                  {qrResult.verified ? 'Credential Verified' : 'Credential Invalid'}
                </p>
                <div className="flex items-center gap-2 mt-0.5">
                  <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-[var(--bg-elevated)] text-[var(--text-muted)]">
                    QR scan
                  </span>
                  {qrResult.reason && (
                    <span className="text-[12px] text-[var(--danger)]/70">{qrResult.reason}</span>
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* Identity from QR */}
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5">
            <p className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest mb-3">Identity</p>
            <div className="space-y-2.5">
              {Object.entries(qrResult.identity).map(([key, value]) => (
                <div key={key} className="flex justify-between items-baseline">
                  <span className="text-[13px] text-[var(--text-muted)] capitalize">{key.replace('_', ' ')}</span>
                  <span className="text-[14px] font-medium text-[var(--text)]">{value}</span>
                </div>
              ))}
            </div>

            <div className="border-t border-[var(--border-subtle)] my-4" />
            <p className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest mb-3">Metadata</p>
            <div className="space-y-2.5">
              {[
                ['Issuer', qrResult.issuer],
                ['Issued', qrResult.issued],
                ['Expires', qrResult.expires],
              ].filter(([,v]) => v).map(([label, value]) => (
                <div key={label as string} className="flex justify-between items-baseline">
                  <span className="text-[13px] text-[var(--text-muted)]">{label}</span>
                  <span className="text-[13px] font-mono text-[var(--text-secondary)]">{value}</span>
                </div>
              ))}
              <div className="flex justify-between items-baseline">
                <span className="text-[13px] text-[var(--text-muted)]">Biometric</span>
                <span className={`text-[12px] font-mono font-medium px-2 py-0.5 rounded-md ${
                  qrResult.has_biometric ? 'text-[var(--accent)] bg-[var(--accent)]/10' : 'text-[var(--text-muted)] bg-[var(--bg-elevated)]'
                }`}>
                  {qrResult.has_biometric ? 'Embedded' : 'None'}
                </span>
              </div>
              {qrResult.avatar_style && (
                <div className="flex justify-between items-baseline">
                  <span className="text-[13px] text-[var(--text-muted)]">Avatar</span>
                  <span className="text-[14px] font-medium text-[var(--text)]">{qrResult.avatar_style}</span>
                </div>
              )}
            </div>
          </div>

          <button onClick={reset}
            className="w-full border border-[var(--border)] rounded-xl py-3.5 text-sm text-[var(--text-secondary)]
                       hover:border-[var(--text-muted)] hover:text-[var(--text)] transition-all">
            Scan another credential
          </button>
        </div>
      )}

      {/* ============================================================= */}
      {/* FILE UPLOAD RESULT (full LSB extraction)                       */}
      {/* ============================================================= */}
      {result && !result.has_credential && (
        <div className="animate-scale-in">
          <div className="rounded-2xl border border-[var(--danger)]/30 bg-[var(--danger)]/5 p-5 glow-danger mb-4">
            <p className="text-[14px] font-semibold text-[var(--danger)] mb-1">No credential found</p>
            <p className="text-[13px] text-[var(--danger)]/70">
              This image does not contain embedded credential data. Only original PNG files work.
            </p>
          </div>
          <button onClick={reset}
            className="w-full border border-[var(--border)] rounded-xl py-3 text-sm text-[var(--text-secondary)]
                       hover:border-[var(--text-muted)] hover:text-[var(--text)] transition-all">
            Scan another
          </button>
        </div>
      )}

      {result && result.has_credential && result.error && (
        <div className="animate-scale-in">
          <div className="rounded-2xl border border-[var(--danger)]/30 bg-[var(--danger)]/5 p-5 glow-danger mb-4">
            <p className="text-[14px] font-semibold text-[var(--danger)] mb-1">Credential unreadable</p>
            <p className="text-[13px] text-[var(--danger)]/70">{result.error}</p>
          </div>
          <button onClick={reset}
            className="w-full border border-[var(--border)] rounded-xl py-3 text-sm text-[var(--text-secondary)]
                       hover:border-[var(--text-muted)] hover:text-[var(--text)] transition-all">
            Scan another
          </button>
        </div>
      )}

      {result && result.has_credential && !result.error && (
        <div className="space-y-3 animate-scale-in">
          <div className={`rounded-2xl border p-5 ${
            isValid
              ? 'border-[var(--accent)]/30 bg-[var(--accent)]/5 glow-accent'
              : 'border-[var(--danger)]/30 bg-[var(--danger)]/5 glow-danger'
          }`}>
            <div className="flex items-center gap-3">
              <div className={`w-10 h-10 rounded-full flex items-center justify-center ${
                isValid ? 'bg-[var(--accent)]/20' : 'bg-[var(--danger)]/20'
              }`}>
                {isValid ? (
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
                <p className={`text-[16px] font-bold ${isValid ? 'text-[var(--accent)]' : 'text-[var(--danger)]'}`}>
                  {isValid ? 'Credential Verified' : 'Credential Invalid'}
                </p>
                <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-[var(--bg-elevated)] text-[var(--text-muted)]">
                  Full LSB extraction
                </span>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5">
            <p className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest mb-3">Identity</p>
            <div className="space-y-2.5">
              {[
                ['Name', result.name], ['Date of birth', result.dob],
                ['Government ID', result.id_number], ['Nationality', result.nationality],
                ['Gender', result.gender], ['Address', result.address],
                ['Phone', result.phone], ['Email', result.email],
              ].filter(([, v]) => v).map(([label, value]) => (
                <div key={label as string} className="flex justify-between items-baseline">
                  <span className="text-[13px] text-[var(--text-muted)]">{label}</span>
                  <span className="text-[14px] font-medium text-[var(--text)]">{value || '\u2014'}</span>
                </div>
              ))}
            </div>

            {result.is_avatar_credential && (
              <>
                <div className="border-t border-[var(--border-subtle)] my-4" />
                <p className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest mb-3">Avatar</p>
                <div className="space-y-2.5">
                  <div className="flex justify-between items-baseline">
                    <span className="text-[13px] text-[var(--text-muted)]">Style</span>
                    <span className="text-[14px] font-medium text-[var(--text)]">{result.avatar_style}</span>
                  </div>
                </div>
              </>
            )}

            <div className="border-t border-[var(--border-subtle)] my-4" />
            <p className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest mb-3">Metadata</p>
            <div className="space-y-2.5">
              {[['Issuer', result.issued_by], ['Issued', result.issued_at], ['Expires', result.expires]].map(([l, v]) => (
                <div key={l as string} className="flex justify-between items-baseline">
                  <span className="text-[13px] text-[var(--text-muted)]">{l}</span>
                  <span className="text-[13px] font-mono text-[var(--text-secondary)]">{v || '\u2014'}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5">
            <p className="text-[11px] font-mono text-[var(--text-muted)] uppercase tracking-widest mb-3">Verification checks</p>
            <CheckRow label="Credential found" value={true} />
            <CheckRow label="AES-256-GCM decryption" value={true} />
            <CheckRow label="Ed25519 signature" value={result.signature_valid} />
            <CheckRow label="Expiry check" value={!result.expired} />
            <CheckRow label="Face embedding" value={result.has_face_embed} />
            {result.is_avatar_credential && <CheckRow label="Avatar style proof" value={true} />}
          </div>

          <button onClick={reset}
            className="w-full border border-[var(--border)] rounded-xl py-3.5 text-sm text-[var(--text-secondary)]
                       hover:border-[var(--text-muted)] hover:text-[var(--text)] transition-all">
            Scan another credential
          </button>
        </div>
      )}
    </div>
  )
}
