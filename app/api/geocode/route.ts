import { NextResponse } from "next/server";
import { geocodeLocation } from "../../../lib/openmeteo";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const query = new URL(request.url).searchParams.get("q")?.trim();
  if (!query || query.length < 2 || query.length > 160) {
    return NextResponse.json({ error: "Enter a place name between 2 and 160 characters." }, { status: 400 });
  }
  try {
    const candidates = await geocodeLocation(query);
    return NextResponse.json({ query, candidates }, { headers: { "Cache-Control": "public, max-age=3600" } });
  } catch (error) {
    return NextResponse.json({ error: error instanceof Error ? error.message : "Geocoding is temporarily unavailable." }, { status: 502 });
  }
}
