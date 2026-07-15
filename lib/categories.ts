import type { DangerCategory } from "./contracts";

export const RISK_CATEGORIES = [
  { key: "low", label: "Low", lower: 0, upper: 20, color: "#2E7D32", icon: "●" },
  { key: "moderate", label: "Moderate", lower: 20, upper: 40, color: "#A3B93A", icon: "▲" },
  { key: "elevated", label: "Elevated", lower: 40, upper: 60, color: "#F2C94C", icon: "◆" },
  { key: "high", label: "High", lower: 60, upper: 80, color: "#E76F51", icon: "■" },
  { key: "extreme", label: "Extreme", lower: 80, upper: 100, color: "#8B0000", icon: "✦" },
] as const;

export function categoryForScore(score: number): DangerCategory {
  if (score < 0 || score > 100 || Number.isNaN(score)) {
    throw new RangeError("danger score must be between 0 and 100 inclusive");
  }
  const match = RISK_CATEGORIES.find((category, index) =>
    index === RISK_CATEGORIES.length - 1
      ? score >= category.lower && score <= category.upper
      : score >= category.lower && score < category.upper,
  );
  if (!match) throw new RangeError("unable to categorize danger score");
  return {
    key: match.key,
    label: match.label,
    color: match.color,
    icon: match.icon,
    range: `${match.lower}-${match.upper}`,
  };
}
