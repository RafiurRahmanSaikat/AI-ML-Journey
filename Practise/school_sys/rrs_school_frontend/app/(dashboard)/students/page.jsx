"use client";

import { useEffect, useState } from "react";
import SectionPage from "@/components/ui/SectionPage";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { apiFetch } from "@/lib/api";

export default function StudentsPage() {
  const [data, setData] = useState(null);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");

  async function loadStudents(search = query) {
    try { setData(await apiFetch(`/api/students/?q=${encodeURIComponent(search)}`)); } catch (requestError) { setError(requestError.message); }
  }
  useEffect(() => { loadStudents(""); }, []);

  return <SectionPage eyebrow="People" title="Students" description="Live student enrollments from the active Django academic session." action="Add student">
    {error && <p className="rounded-xl bg-amber-50 p-4 text-sm text-amber-800">{error}</p>}
    <section className="overflow-hidden rounded-2xl border border-line bg-panel shadow-sm"><form onSubmit={(event) => { event.preventDefault(); loadStudents(); }} className="flex flex-col gap-3 border-b border-line p-4 sm:flex-row"><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search name, ID, or phone..." className="focus-ring min-h-11 flex-1 rounded-xl border border-line px-4 text-sm outline-none focus:border-brand" /><Button type="submit">Search</Button></form><div className="overflow-x-auto"><table className="w-full min-w-[720px] text-left text-sm"><thead className="bg-slate-50 text-xs font-bold uppercase tracking-wider text-muted"><tr>{["Student", "Roll / ID", "Class", "Section", "Group", "Status"].map((column) => <th key={column} className="px-5 py-4">{column}</th>)}</tr></thead><tbody className="divide-y divide-line">{data?.results.map((student) => <tr key={student.enrollment_id} className="hover:bg-slate-50"><td className="px-5 py-4"><p className="font-bold text-ink">{student.name}</p><p className="text-xs text-muted">{student.student_id}</p></td><td className="px-5 py-4 font-semibold text-ink">{student.roll ?? "—"}</td><td className="px-5 py-4 text-muted">{student.class_name}</td><td className="px-5 py-4 text-muted">{student.section || "—"}</td><td className="px-5 py-4 text-muted">{student.group || "—"}</td><td className="px-5 py-4"><Badge tone={student.status === "active" ? "green" : "slate"}>{student.status}</Badge></td></tr>)}</tbody></table>{data && !data.results.length && <p className="p-12 text-center text-sm text-muted">No students matched your search.</p>}</div></section>
  </SectionPage>;
}
