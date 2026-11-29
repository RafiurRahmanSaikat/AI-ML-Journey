export default function Button({ children, variant = "primary", className = "", ...props }) {
  const styles = {
    primary: "bg-brand text-white hover:bg-brand-strong shadow-sm",
    secondary: "border border-line bg-panel text-ink hover:bg-slate-50",
    ghost: "text-muted hover:bg-slate-100 hover:text-ink"
  };
  return <button className={`focus-ring inline-flex min-h-10 items-center justify-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition ${styles[variant]} ${className}`} {...props}>{children}</button>;
}
