import SectionPage, { EmptyTable } from "@/components/ui/SectionPage";
export default function SetupPage() { return <SectionPage eyebrow="Configuration" title="Sessions & classes" description="Configure academic sessions, classes, sections, groups, curriculum, and document templates." action="Add session"><EmptyTable columns={["Configuration", "Session", "Items", "Status"]} /></SectionPage>; }
