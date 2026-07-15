import { NextResponse } from "next/server";
import type { GeocodingCandidate } from "../../../lib/contracts";
import { predictForLocation } from "../../../lib/prediction";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const parameters = new URL(request.url).searchParams;
  const latitude = Number(parameters.get("latitude"));
  const longitude = Number(parameters.get("longitude"));
  const days = Number(parameters.get("days") ?? 7);
  if (!Number.isFinite(latitude) || latitude < -90 || latitude > 90 || !Number.isFinite(longitude) || longitude < -180 || longitude > 180) {
    return NextResponse.json({ error: "Valid latitude and longitude are required." }, { status: 400 });
  }
  if (!Number.isInteger(days) || days < 1 || days > 7) {
    return NextResponse.json({ error: "days must be an integer from 1 to 7." }, { status: 400 });
  }
  const candidate: GeocodingCandidate = {
    id: 0,
    name: parameters.get("name") || `${latitude.toFixed(4)}, ${longitude.toFixed(4)}`,
    displayName: parameters.get("name") || `${latitude.toFixed(4)}, ${longitude.toFixed(4)}`,
    latitude,
    longitude,
    timezone: parameters.get("timezone") || "auto",
    countryCode: parameters.get("countryCode"),
    admin1: parameters.get("admin1"),
    country: parameters.get("country"),
  };
  try {
    const result = await predictForLocation(candidate, days);
    return NextResponse.json(result, {
      headers: {
        "Cache-Control": "public, max-age=900, stale-while-revalidate=900",
        "X-Research-Model": result.modelVersion,
      },
    });
  } catch (error) {
    return NextResponse.json(
      {
        error: "Live context is temporarily unavailable.",
        detail: error instanceof Error ? error.message : "Unknown upstream error",
        probability: null,
      },
      { status: 502 },
    );
  }
}
