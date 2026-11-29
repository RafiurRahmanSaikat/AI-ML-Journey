"use client";

import { useState } from "react";
import Sidebar from "./Sidebar";
import Topbar from "./Topbar";

export default function AppShell({ children }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  return <div className="flex min-h-screen bg-canvas"><Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} /><div className="min-w-0 flex-1"><Topbar onMenu={() => setSidebarOpen(true)} /><main className="mx-auto max-w-[1600px] p-4 sm:p-8">{children}</main></div></div>;
}
