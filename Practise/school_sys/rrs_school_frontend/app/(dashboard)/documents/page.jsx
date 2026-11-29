import SectionPage, { EmptyTable } from "@/components/ui/SectionPage";
export default function DocumentsPage() { return <SectionPage eyebrow="Academic" title="Documents" description="Generate report cards, certificates, admit cards, and save them as PDF, Excel, or CSV." action="Create document"><EmptyTable columns={["Document", "Recipient", "Template", "Created", "Export"]} /></SectionPage>; }
