"use client";

import { useEffect, useState } from "react";
import SectionPage from "@/components/ui/SectionPage";
import Badge from "@/components/ui/Badge";
import { apiFetch } from "@/lib/api";

export default function ExamsPage() {
  const [exams, setExams] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { apiFetch("/api/exams/").then((response) => setExams(response.results)).catch((requestError) => setError(requestError.message)); }, []);
  return <SectionPage eyebrow="Academic" title="Exams" description="Live exams from the active Django session, newest first." action="Add exam">
    {error && <p className="rounded-xl bg-amber-50 p-4 text-sm text-amber-800">{error}</p>}
    <section className="overflow-hidden rounded-2xl border border-line bg-panel shadow-sm"><div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left text-sm"><thead className="bg-slate-50 text-xs font-bold uppercase tracking-wider text-muted"><tr>{["Exam", "Class", "Type", "Session", "Status"].map((column) => <th key={column} className="px-5 py-4">{column}</th>)}</tr></thead><tbody className="divide-y divide-line">{exams?.map((exam) => <tr key={exam.id} className="hover:bg-slate-50"><td className="px-5 py-4 font-bold text-ink">{exam.name}</td><td className="px-5 py-4 text-muted">Class {exam.class_name}</td><td className="px-5 py-4 text-muted">{exam.type}</td><td className="px-5 py-4 text-muted">{exam.session}</td><td className="px-5 py-4"><Badge tone={exam.published ? "green" : "amber"}>{exam.published ? "Published" : "Draft"}</Badge></td></tr>)}</tbody></table>{exams && !exams.length && <p className="p-12 text-center text-sm text-muted">No exams found for the active session.</p>}</div></section>
  </SectionPage>;
}
