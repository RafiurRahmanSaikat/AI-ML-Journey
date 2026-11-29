import SectionPage, { EmptyTable } from "@/components/ui/SectionPage";
export default function SettingsPage() { return <SectionPage eyebrow="Configuration" title="School settings" description="Manage the unified school identity, grading scale, signatures, and configurable identifiers." action="Edit settings"><EmptyTable columns={["Configuration", "Value", "Last updated"]} /></SectionPage>; }
