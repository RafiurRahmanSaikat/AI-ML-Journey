"use client";

import { Bell, Menu, Search } from "lucide-react";
import Button from "@/components/ui/Button";

export default function Topbar({ onMenu }) {
  return <header className="flex min-h-20 items-center justify-between border-b border-line bg-panel px-4 sm:px-8"><div className="flex items-center gap-3"><Button variant="ghost" className="px-2 lg:hidden" onClick={onMenu}><Menu size={21} /></Button><div className="hidden items-center gap-2 rounded-xl bg-slate-50 px-3 py-2 text-sm text-muted sm:flex"><Search size={16} /><span>Search anything...</span><kbd className="ml-12 rounded bg-white px-1.5 py-0.5 text-[10px] ring-1 ring-line">⌘ K</kbd></div></div><div className="flex items-center gap-3"><button className="focus-ring rounded-xl p-2.5 text-muted hover:bg-slate-50"><Bell size={19} /></button><div className="hidden h-8 w-px bg-line sm:block" /><p className="hidden text-right text-xs sm:block"><span className="block font-semibold text-ink">2026 Academic Session</span><span className="text-muted">Current session</span></p><div className="grid size-10 place-items-center rounded-full bg-brand text-sm font-bold text-white">AS</div></div></header>;
}
