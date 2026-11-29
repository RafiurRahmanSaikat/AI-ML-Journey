"use client";

import { useState } from "react";
import { School } from "lucide-react";
import Button from "@/components/ui/Button";
import { login } from "@/lib/api";

export default function LoginPage() {
  const [loading, setLoading] = useState(false);
  async function submit(event) {
    event.preventDefault();
    setLoading(true);
    const form = new FormData(event.currentTarget);
    try {
      await login(form.get("username"), form.get("password"));
      window.location.href = "/";
    } catch (error) {
      setLoading(false);
      window.alert(error.message);
    }
  }
  return <main className="grid min-h-screen place-items-center bg-canvas p-4"><section className="w-full max-w-md rounded-3xl border border-line bg-panel p-6 shadow-xl sm:p-8"><div className="mb-8 text-center"><div className="mx-auto grid size-14 place-items-center rounded-2xl bg-brand text-white"><School size={28} /></div><h1 className="mt-5 text-2xl font-bold text-ink">Welcome back</h1><p className="mt-2 text-sm text-muted">Sign in to your school workspace</p></div><form onSubmit={submit} className="space-y-5"><label className="block text-sm font-semibold text-ink">Username<input required name="username" className="focus-ring mt-2 min-h-12 w-full rounded-xl border border-line bg-white px-4 outline-none transition focus:border-brand" /></label><label className="block text-sm font-semibold text-ink">Password<input required type="password" name="password" className="focus-ring mt-2 min-h-12 w-full rounded-xl border border-line bg-white px-4 outline-none transition focus:border-brand" /></label><Button className="w-full" disabled={loading}>{loading ? "Signing in..." : "Sign in"}</Button></form></section></main>;
}
