"use client";

import { useEffect, useState } from "react";
import { ArrowUpRight, CalendarDays, CheckCircle2, GraduationCap, Users, ClipboardCheck } from "lucide-react";
import StatCard from "@/components/ui/StatCard";
import Badge from "@/components/ui/Badge";
import { apiFetch } from "@/lib/api";

export default function DashboardPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch("/api/dashboard/").then(setData).catch((requestError) => setError(requestError.message));
  }, []);

  if (error) return <ErrorState message={error} />;
  if (!data) return <div className="grid min-h-96 place-items-center text-sm text-muted">Loading your school workspace...</div>;

  return <div className="space-y-8">
    <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-blue-700 via-blue-600 to-indigo-700 p-6 text-white shadow-lg sm:p-8"><div className="relative z-10 max-w-2xl"><p className="text-sm font-semibold text-blue-100">Live Django workspace</p><h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">Keep your school moving forward.</h1><p className="mt-3 max-w-xl text-sm leading-6 text-blue-100">These numbers and exam progress cards are loaded from your running Django backend.</p><div className="mt-6 flex flex-wrap gap-3"><a href="/marks" className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-white px-4 text-sm font-bold text-blue-700 hover:bg-blue-50">Continue mark entry <ArrowUpRight size={16} /></a><a href="/students" className="inline-flex min-h-11 items-center rounded-xl bg-blue-500/40 px-4 text-sm font-bold text-white ring-1 ring-white/20 hover:bg-blue-500/60">View students</a></div></div><div className="absolute -right-16 -top-20 size-72 rounded-full bg-white/10" /></section>
    <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"><StatCard label="Total students" value={data.stats.students} detail="Active enrollments in current session" icon={GraduationCap} /><StatCard label="Active teachers" value={data.stats.teachers} detail={`${data.stats.staff} support staff`} icon={Users} tone="green" /><StatCard label="Exam mark progress" value={`${Math.round(data.exams.reduce((sum, exam) => sum + exam.progress, 0) / Math.max(data.exams.length, 1))}%`} detail="Average marks entered" icon={ClipboardCheck} tone="amber" /><StatCard label="Configured exams" value={data.stats.exams} detail="Current academic session" icon={CalendarDays} /></section>
    <div className="grid gap-6 xl:grid-cols-[1.4fr_1fr]"><section className="rounded-2xl border border-line bg-panel p-5 shadow-sm sm:p-6"><div className="flex items-center justify-between"><div><h2 className="font-bold text-ink">Exam progress</h2><p className="mt-1 text-sm text-muted">Live mark counts from Django</p></div><a href="/exams" className="text-sm font-bold text-brand hover:text-brand-strong">View exams</a></div><div className="mt-6 space-y-5">{data.exams.length ? data.exams.map((exam) => <div key={exam.id}><div className="flex items-center justify-between gap-4 text-sm"><div className="min-w-0"><p className="truncate font-bold text-ink">{exam.name} · Class {exam.class_name}</p><p className="text-xs text-muted">{exam.entered_marks} of {exam.expected_marks} marks entered</p></div><Badge tone={exam.published ? "green" : "amber"}>{exam.published ? "Published" : `${exam.progress}%`}</Badge></div><div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-brand transition-all" style={{ width: `${exam.progress}%` }} /></div></div>) : <p className="py-8 text-center text-sm text-muted">No exams found for the active session.</p>}</div></section><section className="rounded-2xl border border-line bg-panel p-5 shadow-sm sm:p-6"><h2 className="font-bold text-ink">Class enrollment</h2><p className="mt-1 text-sm text-muted">Current session distribution</p><div className="mt-5 divide-y divide-line">{data.classes.map((schoolClass) => <div key={schoolClass.id} className="flex items-center justify-between py-3 first:pt-0"><div className="flex items-center gap-3"><div className="grid size-9 place-items-center rounded-xl bg-blue-50 text-brand"><CheckCircle2 size={17} /></div><div><p className="text-sm font-bold text-ink">Class {schoolClass.name}</p><p className="text-xs text-muted">{schoolClass.sections} sections</p></div></div><span className="text-sm font-bold text-ink">{schoolClass.students}</span></div>)}</div></section></div>
  </div>;
}

function ErrorState({ message }) {
  return <div className="rounded-2xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800"><p className="font-bold">Could not load the Django workspace.</p><p className="mt-1 break-words">{message}</p><a className="mt-4 inline-block font-bold underline" href="/login">Sign in again</a></div>;
}
