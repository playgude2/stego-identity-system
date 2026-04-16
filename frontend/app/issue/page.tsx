'use client'
import { useState, useRef } from 'react'
import Webcam from 'react-webcam'

// Local 3D avatar images in /public/avatars/
const AVATARS = [
  { id: 'glasses-guy', label: 'Glasses Guy', file: '/avatars/glasses-guy.png' },
  { id: 'hoodie-guy', label: 'Hoodie Guy', file: '/avatars/hoodie-guy.png' },
  { id: 'laptop-girl', label: 'Laptop Girl', file: '/avatars/laptop-girl.png' },
  { id: 'smart-teacher', label: 'Smart Teacher', file: '/avatars/smart-teacher.png' },
  { id: 'stylish-teacher', label: 'Stylish Teacher', file: '/avatars/stylish-teacher.png' },
  { id: 'traditional-avatar', label: 'Traditional', file: '/avatars/traditional-avatar.png' },
  { id: 'astronaut', label: 'Astronaut', file: '/avatars/astronaut.png' },
  { id: 'hijab-woman', label: 'Hijab Woman', file: '/avatars/hijab-woman.png' },
  { id: 'santa', label: 'Santa', file: '/avatars/santa.png' },
  { id: 'jester', label: 'Jester', file: '/avatars/jester.png' },
]

export default function IssuePage() {
  const webcamRef = useRef<Webcam>(null)

  const [mode, setMode] = useState<'selfie' | 'avatar' | null>(null)
  const [selfie, setSelfie] = useState<string | null>(null)
  const [selectedAvatar, setSelectedAvatar] = useState<string>('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState(false)

  const capture = () => {
    const img = webcamRef.current?.getScreenshot()
    if (img) setSelfie(img)
  }

  const resetAll = () => {
    setMode(null)
    setSelfie(null)
    setSelectedAvatar('')
    setError(null)
    setSuccess(false)
  }

  const handleIssue = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const data = new FormData(e.currentTarget)
      data.append('mode', mode!)

      if (mode === 'selfie' && selfie) {
        // Send the captured selfie
        const resp = await fetch(selfie)
        const blob = await resp.blob()
        data.append('selfie', blob, 'selfie.png')
      } else if (mode === 'avatar' && selectedAvatar) {
        // Fetch the local avatar image and send it as the image
        const avatarFile = AVATARS.find(a => a.id === selectedAvatar)?.file
        if (!avatarFile) return
        const resp = await fetch(avatarFile)
        const blob = await resp.blob()
        data.append('selfie', blob, `${selectedAvatar}.png`)
      } else {
        return
      }

      const resp = await fetch(
        `${process.env.NEXT_PUBLIC_ISSUER_URL}/issue`,
        { method: 'POST', body: data }
      )
      if (!resp.ok) {
        const err = await resp.json()
        setError(typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail))
        return
      }

      const blob = await resp.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'my-credential.png'
      a.click()
      URL.revokeObjectURL(url)
      setSuccess(true)
    } catch (err) {
      setError(`Network error: ${err}`)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-4xl mx-auto animate-fade-up">
      <div className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight mb-2">Issue credential</h1>
        <p className="text-[14px] text-[var(--text-secondary)] leading-relaxed">
          Create a W3C Verifiable Credential hidden inside an image using steganography.
        </p>
      </div>

      {/* ============================================================= */}
      {/* MODE SELECTOR                                                  */}
      {/* ============================================================= */}
      {mode === null && (
        <div className="grid grid-cols-2 gap-4 animate-fade-up">
          <button type="button" onClick={() => setMode('selfie')}
            className="card-3d group text-left rounded-2xl border border-[var(--border)] bg-white
                       p-6 transition-all duration-200 hover:border-[var(--accent)]">
            <div className="w-12 h-12 rounded-2xl bg-blue-50 flex items-center justify-center mb-4
                          group-hover:bg-blue-100 transition-colors">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>
                <circle cx="12" cy="13" r="4"/>
              </svg>
            </div>
            <p className="text-[16px] font-semibold mb-1">Capture selfie</p>
            <p className="text-[13px] text-[var(--text-muted)] leading-relaxed">
              Use your face photo. Enables biometric face matching at verification.
            </p>
          </button>

          <button type="button" onClick={() => setMode('avatar')}
            className="card-3d group text-left rounded-2xl border border-[var(--border)] bg-white
                       p-6 transition-all duration-200 hover:border-[var(--accent)]">
            <div className="w-12 h-12 rounded-2xl bg-violet-50 flex items-center justify-center mb-4
                          group-hover:bg-violet-100 transition-colors">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#7c3aed" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="12" cy="8" r="5"/><path d="M20 21a8 8 0 1 0-16 0"/>
              </svg>
            </div>
            <p className="text-[16px] font-semibold mb-1">Choose avatar</p>
            <p className="text-[13px] text-[var(--text-muted)] leading-relaxed">
              Pick a 3D avatar image. No camera needed. Credential is hidden inside the avatar.
            </p>
          </button>
        </div>
      )}

      {/* ============================================================= */}
      {/* SELFIE MODE                                                    */}
      {/* ============================================================= */}
      {mode === 'selfie' && (
        <div className="animate-fade-up">
          <button type="button" onClick={resetAll}
            className="text-[13px] text-[var(--text-muted)] hover:text-[var(--accent)] mb-4 transition-colors">
            &larr; Change mode
          </button>

          <div className="mb-5 rounded-2xl border border-[var(--border)] bg-white overflow-hidden shadow-sm">
            {!selfie ? (
              <>
                <Webcam ref={webcamRef} screenshotFormat="image/png"
                  videoConstraints={{ facingMode: 'user', width: 640, height: 640 }}
                  className="w-full aspect-square object-cover" />
                <div className="p-3">
                  <button type="button" onClick={capture}
                    className="w-full bg-[var(--accent)] text-white rounded-xl py-3 text-sm font-semibold
                             btn-primary hover:brightness-110 transition-all">
                    Capture selfie
                  </button>
                </div>
              </>
            ) : (
              <>
                <img src={selfie} className="w-full aspect-square object-cover" alt="Selfie" />
                <div className="p-3">
                  <button type="button" onClick={() => setSelfie(null)}
                    className="w-full border border-[var(--border)] rounded-xl py-2.5 text-sm
                             text-[var(--text-secondary)] hover:text-[var(--text)] transition-all">
                    Retake
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* ============================================================= */}
      {/* AVATAR MODE — pick from local 3D images                        */}
      {/* ============================================================= */}
      {mode === 'avatar' && (
        <div className="animate-fade-up">
          <button type="button" onClick={resetAll}
            className="text-[13px] text-[var(--text-muted)] hover:text-[var(--accent)] mb-4 transition-colors">
            &larr; Change mode
          </button>

          <div className="rounded-2xl border border-[var(--border)] bg-white p-6 mb-4 shadow-sm">
            <p className="text-[13px] font-mono text-[var(--text-muted)] mb-5 uppercase tracking-widest">
              Choose your avatar
            </p>
            <div className="grid grid-cols-5 gap-4">
              {AVATARS.map(a => (
                <button key={a.id} type="button" onClick={() => setSelectedAvatar(a.id === selectedAvatar ? '' : a.id)}
                  className={`card-3d rounded-2xl border-2 p-3 transition-all duration-300 ${
                    selectedAvatar === a.id
                      ? 'border-[var(--accent)] bg-blue-50 shadow-lg shadow-blue-500/15 scale-105'
                      : 'border-transparent hover:border-[var(--border)] hover:bg-[var(--bg-elevated)] hover:shadow-md'
                  }`}>
                  <div className="w-full aspect-square rounded-xl overflow-hidden bg-gradient-to-b from-slate-50 to-slate-100 flex items-center justify-center">
                    <img src={a.file} alt={a.label}
                      className="w-[90%] h-[90%] object-contain drop-shadow-md" loading="lazy" />
                  </div>
                  <p className={`text-[12px] text-center mt-2 truncate font-semibold ${
                    selectedAvatar === a.id ? 'text-[var(--accent)]' : 'text-[var(--text-muted)]'
                  }`}>{a.label}</p>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ============================================================= */}
      {/* IDENTITY FORM                                                  */}
      {/* ============================================================= */}
      {mode !== null && (
        <form onSubmit={handleIssue} className="space-y-3 animate-fade-up stagger-2">
          <div className="rounded-2xl border border-[var(--border)] bg-white p-6 shadow-sm">
            <h2 className="text-[15px] font-semibold mb-4">Identity details</h2>
            <div className="grid sm:grid-cols-2 gap-3">
              <input name="name" placeholder="Full legal name" required
                className="w-full border border-[var(--border)] rounded-xl px-4 py-3 text-sm sm:col-span-2" />
              <input name="dob" type="date" required
                className="w-full border border-[var(--border)] rounded-xl px-4 py-3 text-sm" />
              <input name="id_number" placeholder="Government ID (Aadhaar / Passport)" required
                className="w-full border border-[var(--border)] rounded-xl px-4 py-3 text-sm" />
              <select name="nationality"
                className="w-full border border-[var(--border)] rounded-xl px-4 py-3 text-sm">
                <option value="IN">India</option>
                <option value="GB">United Kingdom</option>
                <option value="US">United States</option>
              </select>
              <select name="gender"
                className="w-full border border-[var(--border)] rounded-xl px-4 py-3 text-sm">
                <option value="">Gender (optional)</option>
                <option value="M">Male</option>
                <option value="F">Female</option>
                <option value="O">Other</option>
              </select>
              <input name="address" placeholder="Residential address (optional)"
                className="w-full border border-[var(--border)] rounded-xl px-4 py-3 text-sm sm:col-span-2" />
              <input name="phone" placeholder="Phone number (optional)" type="tel"
                className="w-full border border-[var(--border)] rounded-xl px-4 py-3 text-sm" />
              <input name="email" placeholder="Email address (optional)" type="email"
                className="w-full border border-[var(--border)] rounded-xl px-4 py-3 text-sm" />
            </div>
          </div>

          <button type="submit"
            disabled={(mode === 'selfie' && !selfie) || (mode === 'avatar' && !selectedAvatar) || loading}
            className="w-full bg-[var(--accent)] text-white rounded-xl py-3.5 text-sm font-semibold
                       btn-primary transition-all duration-200 hover:brightness-110 shadow-lg shadow-blue-500/20
                       disabled:opacity-30 disabled:cursor-not-allowed disabled:hover:brightness-100">
            {loading ? 'Issuing credential...' : 'Issue credential'}
          </button>
        </form>
      )}

      {error && (
        <div className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 animate-scale-in">
          <p className="text-[13px] text-[var(--danger)]">{error}</p>
        </div>
      )}
      {success && (
        <div className="mt-4 rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 glow-accent animate-scale-in">
          <p className="text-[13px] text-[var(--accent)]">
            Credential issued and downloaded. The image contains your encrypted verifiable credential.
          </p>
        </div>
      )}
    </div>
  )
}
