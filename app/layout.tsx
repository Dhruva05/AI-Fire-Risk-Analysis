import type { Metadata } from "next";
import { IBM_Plex_Mono, Inter } from "next/font/google";
import { headers } from "next/headers";
import "maplibre-gl/dist/maplibre-gl.css";
import "./globals.css";

const sans = Inter({ variable: "--font-sans", subsets: ["latin"] });
const mono = IBM_Plex_Mono({ variable: "--font-mono", subsets: ["latin"], weight: ["400", "500", "600"] });

export async function generateMetadata(): Promise<Metadata> {
  const requestHeaders = await headers();
  const host = requestHeaders.get("x-forwarded-host") ?? requestHeaders.get("host") ?? "localhost:3000";
  const protocol = requestHeaders.get("x-forwarded-proto") ?? (host.startsWith("localhost") ? "http" : "https");
  let metadataBase: URL;
  try { metadataBase = new URL(`${protocol}://${host}`); }
  catch { metadataBase = new URL("http://localhost:3000"); }
  return {
    metadataBase,
    title: { default: "Global Wildland Fire Risk Explorer", template: "%s · Fire Risk Explorer" },
    description: "Private research beta for validation-gated next-local-day satellite-detected wildland fire occurrence risk.",
    applicationName: "Global Wildland Fire Risk Explorer",
    openGraph: {
      type: "website",
      title: "Global Wildland Fire Risk Explorer",
      description: "Wildland fire risk, without false precision.",
      images: [{ url: "/og.png", width: 1200, height: 630, alt: "Global Wildland Fire Risk Explorer research-console preview" }],
    },
    robots: { index: false, follow: false },
  };
}

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body className={`${sans.variable} ${mono.variable}`}>{children}</body></html>;
}
