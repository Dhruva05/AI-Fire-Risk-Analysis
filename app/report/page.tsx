import { Download, ExternalLink, FileCheck2 } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { SiteHeader } from "../components/SiteHeader";

export const metadata: Metadata = { title: "Technical Report", description: "Compiled literature, methodology, validation design, limitations, and next steps." };

export default function ReportPage() {
  return <div className="app-shell"><SiteHeader active="report" /><main className="document-page report-page">
    <header className="document-hero"><span className="eyebrow">TECHNICAL REPORT · JULY 2026</span><h1>The evidence, model contract, and <em>validation boundary.</em></h1><p>The compiled report distinguishes literature findings from fixture engineering evidence and from the archive-backed results still required before probability release.</p></header>
    <section className="report-object">
      <div className="report-cover"><span className="report-kicker">GLOBAL WILDLAND FIRE RISK EXPLORER</span><div><span>TECHNICAL REPORT 01</span><h2>Humidity, Fire Weather,<br />and Next-Day Occurrence Risk</h2></div><dl><div><dt>MODEL</dt><dd>global-v1 research fixture</dd></div><div><dt>DATA STATUS</dt><dd>Live context + synthetic QA fixture</dd></div><div><dt>PROBABILITY</dt><dd>Withheld by validation gate</dd></div></dl></div>
      <div className="report-details"><FileCheck2 size={28} /><span className="eyebrow">REPRODUCIBLE PDF</span><h2>Global Wildland Fire Risk Report</h2><p>Literature findings, target and metric definitions, data provenance, FWI implementation, humidity/VPD analysis plan, model specification, robustness checks, health interpretation, limitations, next steps, and further questions.</p><div className="report-actions"><a href="/report/global_wildland_fire_risk_report.pdf" target="_blank"><ExternalLink size={17} /> Open PDF</a><a href="/report/global_wildland_fire_risk_report.pdf" download><Download size={17} /> Save a copy</a></div><small>Model version: global-v1-research-fixture.1 · Report build date: 2026-07-15</small></div>
    </section>
    <section className="report-chapters"><span className="eyebrow">CONTENTS</span><div>{["Technical summary", "Literature findings", "Scope & definitions", "Data provenance", "Humidity relationship", "Model specification", "Validation & robustness", "Health context", "Limitations", "Recommended next steps"].map((chapter, index) => <span key={chapter}><b>{String(index + 1).padStart(2, "0")}</b>{chapter}</span>)}</div></section>
    <section className="release-gate compact"><FileCheck2 /><div><span className="eyebrow">AUDIT NOTE</span><h2>No fabricated performance claims.</h2><p>The PDF reports fixture-only computations as software QA. Temporal/spatial PR-AUC, Brier skill, calibration, SHAP, and lead-degradation results remain “not evaluated” until credentialed archives are prepared.</p></div></section>
    <footer className="document-footer"><Link href="/">← Return to explorer</Link><Link href="/methodology">Review methodology →</Link></footer>
  </main></div>;
}
