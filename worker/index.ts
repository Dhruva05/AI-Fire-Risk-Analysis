/** Cloudflare Worker entry point for the vinext-starter template. */
import { handleImageOptimization, DEFAULT_DEVICE_SIZES, DEFAULT_IMAGE_SIZES } from "vinext/server/image-optimization";
import handler from "vinext/server/app-router-entry";

interface Env {
  ASSETS: Fetcher;
  DB?: D1Database;
  LOOKUPS?: R2Bucket;
  FIRMS_MAP_KEY?: string;
  IMAGES: {
    input(stream: ReadableStream): {
      transform(options: Record<string, unknown>): {
        output(options: { format: string; quality: number }): Promise<{ response(): Response }>;
      };
    };
  };
}

interface ExecutionContext {
  waitUntil(promise: Promise<unknown>): void;
  passThroughOnException(): void;
}

// Image security config. SVG sources with .svg extension auto-skip the
// optimization endpoint on the client side (served directly, no proxy).
// To route SVGs through the optimizer (with security headers), set
// dangerouslyAllowSVG: true in next.config.js and uncomment below:
// const imageConfig: ImageConfig = { dangerouslyAllowSVG: true };

const worker = {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const url = new URL(request.url);

    if (url.pathname === "/api/firms") {
      return handleFirms(request, env);
    }

    if (url.pathname === "/_vinext/image") {
      const allowedWidths = [...DEFAULT_DEVICE_SIZES, ...DEFAULT_IMAGE_SIZES];
      return handleImageOptimization(request, {
        fetchAsset: (path) => env.ASSETS.fetch(new Request(new URL(path, request.url))),
        transformImage: async (body, { width, format, quality }) => {
          const result = await env.IMAGES.input(body).transform(width > 0 ? { width } : {}).output({ format, quality });
          return result.response();
        },
      }, allowedWidths);
    }

    return handler.fetch(request, env, ctx);
  },
};

async function handleFirms(request: Request, env: Env): Promise<Response> {
  const url = new URL(request.url);
  const bbox = (url.searchParams.get("bbox") ?? "").split(",").map(Number);
  const days = Math.min(5, Math.max(1, Number(url.searchParams.get("days") ?? 2)));
  if (bbox.length !== 4 || bbox.some((value) => !Number.isFinite(value))) {
    return Response.json({ error: "bbox must be west,south,east,north" }, { status: 400 });
  }
  const [west, south, east, north] = bbox;
  if (west < -180 || east > 180 || south < -90 || north > 90 || west >= east || south >= north || east - west > 12 || north - south > 12) {
    return Response.json({ error: "bbox is invalid or too large" }, { status: 400 });
  }
  if (!env.FIRMS_MAP_KEY) {
    return Response.json(
      {
        configured: false,
        detections: [],
        sourceTimestamp: null,
        warning: "NASA FIRMS live observations are not configured. Missing observations are not evidence of no fire.",
      },
      { headers: { "Cache-Control": "public, max-age=300" } },
    );
  }
  const area = bbox.join(",");
  const sensors = ["VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT"];
  try {
    const responses = await Promise.all(
      sensors.map((sensor) =>
        fetch(`https://firms.modaps.eosdis.nasa.gov/api/area/csv/${encodeURIComponent(env.FIRMS_MAP_KEY!)}/${sensor}/${area}/${days}`),
      ),
    );
    if (responses.some((response) => !response.ok)) {
      throw new Error(`FIRMS upstream status ${responses.map((response) => response.status).join(",")}`);
    }
    const csv = await Promise.all(responses.map((response) => response.text()));
    const detections = csv.flatMap((text, index) => parseFirmsCsv(text, sensors[index]));
    return Response.json(
      {
        configured: true,
        detections,
        sensors,
        sourceTimestamp: new Date().toISOString(),
        warning: "Live hotspots are satellite observations only; they are not predictions and are excluded from model features.",
      },
      { headers: { "Cache-Control": "public, max-age=900, stale-while-revalidate=900" } },
    );
  } catch (error) {
    return Response.json(
      {
        configured: true,
        detections: [],
        sourceTimestamp: null,
        warning: "NASA FIRMS observations are temporarily unavailable. Missing observations are not evidence of no fire.",
        detail: error instanceof Error ? error.message : "Unknown error",
      },
      { status: 502, headers: { "Cache-Control": "no-store" } },
    );
  }
}

function parseFirmsCsv(text: string, sensor: string) {
  const lines = text.trim().split(/\r?\n/);
  if (lines.length < 2) return [];
  const header = splitCsvLine(lines[0]);
  const index = Object.fromEntries(header.map((name, position) => [name, position]));
  return lines.slice(1).map(splitCsvLine).flatMap((row) => {
    const latitude = Number(row[index.latitude]);
    const longitude = Number(row[index.longitude]);
    if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return [];
    return [{
      latitude,
      longitude,
      acquiredAt: `${row[index.acq_date] ?? ""}T${String(row[index.acq_time] ?? "0000").padStart(4, "0").replace(/(\d{2})(\d{2})/, "$1:$2")}:00Z`,
      satellite: row[index.satellite] || sensor,
      confidence: row[index.confidence] || "unknown",
      source: "NASA FIRMS observation",
    }];
  });
}

function splitCsvLine(line: string): string[] {
  const values: string[] = [];
  let current = "";
  let quoted = false;
  for (let index = 0; index < line.length; index += 1) {
    const character = line[index];
    if (character === '"') {
      if (quoted && line[index + 1] === '"') {
        current += '"';
        index += 1;
      } else {
        quoted = !quoted;
      }
    } else if (character === "," && !quoted) {
      values.push(current);
      current = "";
    } else {
      current += character;
    }
  }
  values.push(current);
  return values;
}

export default worker;
