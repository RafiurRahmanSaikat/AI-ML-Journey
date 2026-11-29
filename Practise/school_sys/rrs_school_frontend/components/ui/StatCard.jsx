export default function StatCard({ label, value, detail, icon: Icon, tone = "blue" }) {
  return (
    <article className="rounded-2xl border border-line bg-panel p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
      <div className="flex items-start justify-between gap-4">
        <div><p className="text-sm font-medium text-muted">{label}</p><p className="mt-2 text-3xl font-bold tracking-tight text-ink">{value}</p></div>
        <div className={`rounded-xl p-3 ${tone === "green" ? "bg-emerald-50 text-emerald-600" : tone === "amber" ? "bg-amber-50 text-amber-600" : "bg-blue-50 text-blue-600"}`}><Icon size={20} /></div>
      </div>
      <p className="mt-4 text-xs text-muted">{detail}</p>
    </article>
  );
}
