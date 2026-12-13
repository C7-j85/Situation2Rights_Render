import { useState } from "react";
import { Link, NavLink } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { DISCLAIMER } from "../services/api";
import BackendStatus from "../components/BackendStatus";

const links = [["/", "Home"], ["/analyze", "Analyse"], ["/explorer", "Legal explorer"], ["/admin", "Admin"]] as const;

export default function MainLayout({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:m-2 focus:rounded focus:bg-white focus:p-2">Skip to content</a>
      <header className="sticky top-0 z-30 border-b border-white/10 bg-midnight-900/95 backdrop-blur">
        <nav className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3" aria-label="Main">
          <Link to="/" className="flex items-center gap-2 text-lg font-bold text-white">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-indigo2-500">✓</span> Situation2Rights
          </Link>
          <div className="hidden gap-1 md:flex">
            {links.map(([to, label]) => (
              <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => `rounded-lg px-3 py-2 text-sm font-medium ${isActive ? "bg-white/15 text-white" : "text-lav-200 hover:bg-white/10"}`}>{label}</NavLink>
            ))}
          </div>
          <button className="rounded-lg p-2 text-white md:hidden" aria-expanded={open} aria-label="Toggle menu" onClick={() => setOpen(!open)}>☰</button>
        </nav>
        <AnimatePresence>
          {open && (
            <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden md:hidden">
              <div className="flex flex-col gap-1 px-4 pb-3">
                {links.map(([to, label]) => (<NavLink key={to} to={to} end={to === "/"} onClick={() => setOpen(false)} className="rounded-lg px-3 py-2 text-lav-100 hover:bg-white/10">{label}</NavLink>))}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </header>
      <BackendStatus />
      <main id="main" className="flex-1">{children}</main>
      <footer className="border-t border-lav-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-6 text-sm text-slate-600">
          <p role="note"><strong>Disclaimer.</strong> {DISCLAIMER}</p>
          <p className="mt-2 text-xs text-slate-500">Coverage is limited to the documents listed in the Legal explorer; it is not complete coverage of Indian or Karnataka law.</p>
        </div>
      </footer>
    </div>
  );
}
