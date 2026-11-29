import "./globals.css";

export const metadata = {
  title: "RRS School Management",
  description: "Modern school management workspace"
};

export default function RootLayout({ children }) {
  return <html lang="en"><body>{children}</body></html>;
}
