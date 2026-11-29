"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { X, LogOut } from "lucide-react";
import { navigation } from "@/lib/navigation";

export default function Sidebar({ open, onClose }) {
  const pathname = usePathname();
  return (
    <>
      {open && <button aria-label="Close menu" onClick={onClose} className="fixed inset-0 z-30 bg-slate-950/40 lg:hidden" />}
      <aside className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-line bg-panel px-4 py-5 transition-transform lg:static lg:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="flex items-center justify-between px-3">
          <div className="flex items-center gap-3"><div className="grid size-10 place-items-center rounded-xl bg-brand font-bold text-white">R</div><div><p className="font-bold text-ink">RRS High School</p><p className="text-xs text-muted">Academic workspace</p></div></div>
          <button onClick={onClose} className="focus-ring rounded-lg p-2 text-muted hover:bg-slate-100 lg:hidden"><X size={18} /></button>
        </div>
        <nav className="mt-8 flex-1 space-y-6 overflow-y-auto">
          {navigation.map((group) => <div key={group.label}><p className="px-3 text-[11px] font-bold uppercase tracking-[0.16em] text-slate-400">{group.label}</p><div className="mt-2 space-y-1">{group.items.map(({ label, href, icon: Icon }) => { const active = pathname === href || (href !== "/" && pathname.startsWith(href)); return <Link key={href} href={href} onClick={onClose} className={`focus-ring flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm font-semibold transition ${active ? "bg-blue-50 text-brand" : "text-muted hover:bg-slate-50 hover:text-ink"}`}><Icon size={18} />{label}</Link>; })}</div></div>)}
        </nav>
        <div className="rounded-2xl bg-slate-50 p-4"><div className="flex items-center gap-3"><div className="grid size-9 place-items-center rounded-full bg-slate-200 text-sm font-bold text-slate-600">AS</div><div className="min-w-0"><p className="truncate text-sm font-bold text-ink">Admin user</p><p className="text-xs text-muted">Administrator</p></div></div><button className="mt-4 flex items-center gap-2 text-xs font-semibold text-muted hover:text-ink"><LogOut size={15} />Sign out</button></div>
      </aside>
    </>
  );
}
