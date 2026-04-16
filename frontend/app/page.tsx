import Link from "next/link";
import { PlusCircle, ScanLine, ShieldCheck, ListFilter, Lock, Fingerprint, Eye, FileCheck, Cpu, QrCode } from "lucide-react";

// Floating avatar bubbles — DiceBear previews that orbit around the hero
const FLOATING_AVATARS = [
  { style: "adventurer", seed: "float-1", size: 72, className: "top-[8%] left-[8%] float-1", color: "#dbeafe" },
  { style: "avataaars", seed: "float-2", size: 64, className: "top-[4%] right-[12%] float-2", color: "#fce7f3" },
  { style: "big-ears", seed: "float-3", size: 56, className: "top-[30%] left-[3%] float-3", color: "#d1fae5" },
  { style: "micah", seed: "float-4", size: 68, className: "top-[22%] right-[5%] float-4", color: "#fef3c7" },
  { style: "pixel-art", seed: "float-5", size: 52, className: "bottom-[22%] left-[6%] float-5", color: "#e0e7ff" },
  { style: "lorelei", seed: "float-6", size: 60, className: "bottom-[15%] right-[8%] float-6", color: "#ffe4e6" },
  { style: "notionists", seed: "float-7", size: 48, className: "bottom-[35%] right-[2%] float-1", color: "#ccfbf1" },
  { style: "adventurer", seed: "float-8", size: 44, className: "bottom-[5%] left-[15%] float-4", color: "#f3e8ff" },
];

// Icon bubble decorations (like the Panolocal reference)
const ICON_BUBBLES = [
  { Icon: Lock, className: "top-[18%] left-[14%] float-2", color: "#2563eb", bg: "#dbeafe" },
  { Icon: Fingerprint, className: "top-[12%] right-[18%] float-4", color: "#059669", bg: "#d1fae5" },
  { Icon: Eye, className: "bottom-[28%] left-[10%] float-3", color: "#d946ef", bg: "#fae8ff" },
  { Icon: Cpu, className: "bottom-[18%] right-[14%] float-5", color: "#ea580c", bg: "#ffedd5" },
  { Icon: QrCode, className: "top-[38%] right-[10%] float-6", color: "#0891b2", bg: "#cffafe" },
  { Icon: FileCheck, className: "bottom-[8%] right-[22%] float-1", color: "#4f46e5", bg: "#e0e7ff" },
];

export default function Home() {
  return (
    <div className="max-w-5xl mx-auto">
      {/* ============================================================= */}
      {/* HERO with floating avatars                                     */}
      {/* ============================================================= */}
      <div className="relative min-h-[520px] flex flex-col items-center justify-center mb-12">

        {/* Floating avatar bubbles */}
        {FLOATING_AVATARS.map((a, i) => (
          <div
            key={i}
            className={`absolute ${a.className} hidden md:block animate-fade-in`}
            style={{ animationDelay: `${200 + i * 120}ms` }}
          >
            <div
              className="rounded-full shadow-lg border-2 border-white overflow-hidden"
              style={{ width: a.size, height: a.size, background: a.color }}
            >
              <img
                src={`https://api.dicebear.com/7.x/${a.style}/svg?seed=${a.seed}&size=${a.size * 2}&backgroundColor=b6e3f4,c0aede,d1d4f9,ffd5dc,ffdfbf`}
                alt=""
                className="w-full h-full"
                loading="lazy"
              />
            </div>
          </div>
        ))}

        {/* Floating icon bubbles */}
        {ICON_BUBBLES.map((b, i) => (
          <div
            key={`icon-${i}`}
            className={`absolute ${b.className} hidden md:block animate-fade-in`}
            style={{ animationDelay: `${400 + i * 100}ms` }}
          >
            <div
              className="w-11 h-11 rounded-xl shadow-md flex items-center justify-center border border-white/60"
              style={{ background: b.bg }}
            >
              <b.Icon size={20} color={b.color} strokeWidth={1.8} />
            </div>
          </div>
        ))}

        {/* Hero content */}
        <div className="relative z-10 text-center animate-fade-up">
          <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full
                        border border-[var(--border)] bg-white mb-8 shadow-sm">
            <span className="w-2 h-2 rounded-full bg-[var(--accent)] animate-pulse" />
            <span className="text-[12px] font-mono text-[var(--text-secondary)] tracking-wide uppercase">
              Steganographic Identity Protocol
            </span>
          </div>

          <h1 className="text-5xl sm:text-6xl font-bold tracking-tight leading-[1.08] mb-6">
            Your{" "}
            <span className="relative inline-block">
              <span className="relative z-10">Identity</span>
              <span className="absolute inset-x-0 bottom-1 h-3 bg-[var(--accent-light)] rounded-sm -z-0" />
            </span>
            {" "}credentials
            <br />
            <span className="text-[var(--accent)]">hidden in plain sight</span>
          </h1>

          <p className="text-[var(--text-secondary)] text-lg max-w-xl mx-auto leading-relaxed mb-10">
            W3C Verifiable Credentials embedded invisibly inside images
            using LSB steganography. Your photo is your proof.
          </p>

          <div className="flex items-center justify-center gap-4">
            <Link
              href="/issue"
              className="inline-flex items-center gap-2 bg-[var(--accent)] text-white
                       px-7 py-3.5 rounded-xl text-[15px] font-semibold shadow-lg shadow-blue-500/20
                       btn-primary hover:brightness-110 transition-all duration-200"
            >
              <PlusCircle size={18} strokeWidth={2} />
              Issue credential
            </Link>
            <Link
              href="/scan"
              className="inline-flex items-center gap-2 bg-white text-[var(--text)]
                       px-7 py-3.5 rounded-xl text-[15px] font-semibold border border-[var(--border)]
                       shadow-sm hover:border-[var(--accent)] hover:text-[var(--accent)] transition-all duration-200"
            >
              <ScanLine size={18} strokeWidth={2} />
              Scan credential
            </Link>
          </div>
        </div>
      </div>

      {/* ============================================================= */}
      {/* ACTION CARDS — 2x2 with 3D hover                              */}
      {/* ============================================================= */}
      <div className="grid sm:grid-cols-2 gap-5 mb-16 animate-fade-up stagger-2">
        <Link href="/issue" className="card-3d group relative rounded-2xl border border-[var(--border)]
                     bg-white p-8 hover:border-[var(--accent)]/40">
          <div className="w-14 h-14 rounded-2xl bg-blue-50 flex items-center justify-center mb-5
                        group-hover:bg-blue-100 transition-colors duration-300">
            <PlusCircle size={26} className="text-[var(--accent)]" strokeWidth={1.5} />
          </div>
          <h3 className="text-lg font-semibold mb-2">Issue credential</h3>
          <p className="text-[14px] text-[var(--text-muted)] leading-relaxed">
            Create a verifiable credential embedded in your selfie or choose from multiple avatar styles
          </p>
          <div className="absolute top-8 right-8 text-[var(--text-muted)] group-hover:text-[var(--accent)]
                        group-hover:translate-x-1 transition-all duration-300">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 12h14M12 5l7 7-7 7"/>
            </svg>
          </div>
        </Link>

        <Link href="/scan" className="card-3d group relative rounded-2xl border border-[var(--border)]
                     bg-white p-8 hover:border-[var(--accent)]/40">
          <div className="w-14 h-14 rounded-2xl bg-emerald-50 flex items-center justify-center mb-5
                        group-hover:bg-emerald-100 transition-colors duration-300">
            <ScanLine size={26} className="text-emerald-600" strokeWidth={1.5} />
          </div>
          <h3 className="text-lg font-semibold mb-2">Scan credential</h3>
          <p className="text-[14px] text-[var(--text-muted)] leading-relaxed">
            Scan the QR code with your camera or upload the PNG for full LSB extraction and verification
          </p>
          <div className="absolute top-8 right-8 text-[var(--text-muted)] group-hover:text-emerald-600
                        group-hover:translate-x-1 transition-all duration-300">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 12h14M12 5l7 7-7 7"/>
            </svg>
          </div>
        </Link>

        <Link href="/verify" className="card-3d group relative rounded-2xl border border-[var(--border)]
                     bg-white p-8 hover:border-[var(--accent)]/40">
          <div className="w-14 h-14 rounded-2xl bg-violet-50 flex items-center justify-center mb-5
                        group-hover:bg-violet-100 transition-colors duration-300">
            <ShieldCheck size={26} className="text-violet-600" strokeWidth={1.5} />
          </div>
          <h3 className="text-lg font-semibold mb-2">Verify with face match</h3>
          <p className="text-[14px] text-[var(--text-muted)] leading-relaxed">
            Full biometric verification -- match a live face against the credential&rsquo;s FaceNet embedding
          </p>
          <div className="absolute top-8 right-8 text-[var(--text-muted)] group-hover:text-violet-600
                        group-hover:translate-x-1 transition-all duration-300">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 12h14M12 5l7 7-7 7"/>
            </svg>
          </div>
        </Link>

        <Link href="/request" className="card-3d group relative rounded-2xl border border-[var(--border)]
                     bg-white p-8 hover:border-[var(--accent)]/40">
          <div className="w-14 h-14 rounded-2xl bg-amber-50 flex items-center justify-center mb-5
                        group-hover:bg-amber-100 transition-colors duration-300">
            <ListFilter size={26} className="text-amber-600" strokeWidth={1.5} />
          </div>
          <h3 className="text-lg font-semibold mb-2">Request proof</h3>
          <p className="text-[14px] text-[var(--text-muted)] leading-relaxed">
            Selective disclosure -- pick a scenario like Airport or KYC and request only the fields you need
          </p>
          <div className="absolute top-8 right-8 text-[var(--text-muted)] group-hover:text-amber-600
                        group-hover:translate-x-1 transition-all duration-300">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 12h14M12 5l7 7-7 7"/>
            </svg>
          </div>
        </Link>
      </div>

      {/* ============================================================= */}
      {/* TECH PILLS                                                     */}
      {/* ============================================================= */}
      <div className="flex flex-wrap justify-center gap-2.5 animate-fade-in stagger-4">
        {["Ed25519", "AES-256-GCM", "FaceNet", "LSB Stego", "W3C VC", "QR Scan"].map((t) => (
          <span key={t} className="px-4 py-1.5 rounded-full border border-[var(--border)]
                                    text-[12px] font-mono text-[var(--text-muted)] bg-white shadow-sm">
            {t}
          </span>
        ))}
      </div>
    </div>
  );
}
