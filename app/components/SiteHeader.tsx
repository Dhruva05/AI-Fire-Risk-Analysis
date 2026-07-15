import { CircleDot, FileText, FlaskConical, Map } from "lucide-react";
import Link from "next/link";

export function SiteHeader({ active = "explorer" }: { active?: "explorer" | "methodology" | "report" }) {
  return (
    <header className="site-header">
      <Link href="/" className="brand" aria-label="Global Wildland Fire Risk Explorer home">
        <span className="brand-mark" aria-hidden="true"><CircleDot size={18} strokeWidth={1.8} /></span>
        <span><strong>FIRE//RISK</strong><small>GLOBAL RESEARCH BETA</small></span>
      </Link>
      <nav aria-label="Primary navigation">
        <Link href="/" aria-current={active === "explorer" ? "page" : undefined}><Map size={15} /> Explorer</Link>
        <Link href="/methodology" aria-current={active === "methodology" ? "page" : undefined}><FlaskConical size={15} /> Methodology</Link>
        <Link href="/report" aria-current={active === "report" ? "page" : undefined}><FileText size={15} /> Report</Link>
      </nav>
      <div className="system-status"><span aria-hidden="true" /> RESEARCH MODE</div>
    </header>
  );
}
