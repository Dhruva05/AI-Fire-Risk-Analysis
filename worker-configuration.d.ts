/// <reference types="@cloudflare/workers-types" />

interface Env {
  ASSETS: Fetcher;
  DB: D1Database;
  LOOKUPS: R2Bucket;
  FIRMS_MAP_KEY?: string;
}
