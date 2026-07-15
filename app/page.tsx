import type { Metadata } from "next";
import { Explorer } from "./components/Explorer";

export const metadata: Metadata = {
  title: "Fire Risk Explorer",
  description: "A validation-gated research explorer for next-local-day wildland fire occurrence danger, weather, air quality, UV, and satellite observations.",
};

export default function Home() {
  return <Explorer />;
}
