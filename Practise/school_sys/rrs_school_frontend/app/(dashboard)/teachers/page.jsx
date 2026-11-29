import SectionPage, { EmptyTable } from "@/components/ui/SectionPage";
export default function TeachersPage() { return <SectionPage eyebrow="People" title="Teachers & staff" description="Keep staff profiles, roles, and teaching assignments organized." action="Add staff"><EmptyTable columns={["Staff member", "Role", "Phone", "Status"]} /></SectionPage>; }
