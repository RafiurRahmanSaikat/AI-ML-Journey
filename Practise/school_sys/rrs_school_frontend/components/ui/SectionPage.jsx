import { ArrowUpRight, Search } from "lucide-react";
import Button from "./Button";

export default function SectionPage({ eyebrow, title, description, action, children }) {
  return <div className="space-y-6"><header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end"><div><p className="text-xs font-bold uppercase tracking-[0.16em] text-brand">{eyebrow}</p><h1 className="mt-2 text-3xl font-bold tracking-tight text-ink">{title}</h1><p className="mt-2 max-w-2xl text-sm text-muted">{description}</p></div>{action && <Button><span>{action}</span><ArrowUpRight size={16} /></Button>}</header>{children}</div>;
}

export function EmptyTable({ columns = ["Name", "Status", "Updated"] }) {
  return <section className="overflow-hidden rounded-2xl border border-line bg-panel shadow-sm"><div className="flex flex-col gap-3 border-b border-line p-4 sm:flex-row sm:items-center sm:justify-between"><div className="flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-2 text-sm text-muted"><Search size={16} /><span>Search records...</span></div><Button variant="secondary">Filters</Button></div><div className="overflow-x-auto"><table className="w-full min-w-[620px] text-left text-sm"><thead className="bg-slate-50 text-xs font-bold uppercase tracking-wider text-muted"><tr>{columns.map((column) => <th key={column} className="px-5 py-4">{column}</th>)}</tr></thead><tbody><tr><td colSpan={columns.length} className="px-5 py-16 text-center text-muted">Connect this view to the Django JSON endpoint described in <code>docs/API.md</code>.</td></tr></tbody></table></div></section>;
}
