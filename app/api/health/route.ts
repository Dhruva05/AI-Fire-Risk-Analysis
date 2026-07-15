import { NextResponse } from "next/server";

export async function GET() {
  return NextResponse.json({
    status: "ok",
    modelVersion: "global-v1-research-fixture.1",
    probabilityReleaseEligible: false,
    purpose: "educational research beta",
  });
}
