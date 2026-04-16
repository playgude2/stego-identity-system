import type { Metadata } from "next";
import { DM_Sans, JetBrains_Mono } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const dmSans = DM_Sans({
  variable: "--font-dm-sans",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

const jetbrainsMono = JetBrains_Mono({
  variable: "--font-jetbrains-mono",
  subsets: ["latin"],
  weight: ["400", "500"],
});

export const metadata: Metadata = {
  title: "StegoIdentity",
  description: "Verifiable identity credentials hidden in plain sight",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${dmSans.variable} ${jetbrainsMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        {/* Navigation */}
        <nav className="border-b border-[var(--border-subtle)] px-6 py-4">
          <div className="max-w-5xl mx-auto flex items-center justify-between">
            <Link href="/" className="flex items-center gap-2.5 group">
              <div className="w-7 h-7 rounded-lg bg-[var(--accent)] flex items-center justify-center
                            transition-transform duration-200 group-hover:scale-110">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#ffffff" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
                  <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
                </svg>
              </div>
              <span className="text-[15px] font-semibold tracking-tight text-[var(--text)]">
                StegoIdentity
              </span>
            </Link>
            <div className="flex items-center gap-1">
              <Link href="/issue" className="px-3 py-1.5 text-[13px] text-[var(--text-secondary)] hover:text-[var(--text)]
                            rounded-lg hover:bg-[var(--bg-elevated)] transition-all duration-200">
                Issue
              </Link>
              <Link href="/scan" className="px-3 py-1.5 text-[13px] text-[var(--text-secondary)] hover:text-[var(--text)]
                            rounded-lg hover:bg-[var(--bg-elevated)] transition-all duration-200">
                Scan
              </Link>
              <Link href="/verify" className="px-3 py-1.5 text-[13px] text-[var(--text-secondary)] hover:text-[var(--text)]
                            rounded-lg hover:bg-[var(--bg-elevated)] transition-all duration-200">
                Verify
              </Link>
              <Link href="/request" className="px-3 py-1.5 text-[13px] text-[var(--text-secondary)] hover:text-[var(--text)]
                            rounded-lg hover:bg-[var(--bg-elevated)] transition-all duration-200">
                Request
              </Link>
            </div>
          </div>
        </nav>

        {/* Content */}
        <main className="flex-1 py-10 px-6">
          {children}
        </main>

        {/* Footer */}
        <footer className="border-t border-[var(--border-subtle)] px-6 py-4">
          <div className="max-w-5xl mx-auto flex items-center justify-between">
            <p className="text-[11px] text-[var(--text-muted)] font-mono">
              Ed25519 + AES-256-GCM + LSB Steganography
            </p>
            <p className="text-[11px] text-[var(--text-muted)]">
              W3C Verifiable Credentials
            </p>
          </div>
        </footer>
      </body>
    </html>
  );
}
