import SectionPage, { EmptyTable } from "@/components/ui/SectionPage";
export default function ResultsPage() { return <SectionPage eyebrow="Academic" title="Results" description="Review merit, subject components, GPA, grades, and server-generated exports." action="Open results"><EmptyTable columns={["Student", "Roll", "Total", "GPA", "Result"]} /></SectionPage>; }
