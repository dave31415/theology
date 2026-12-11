// A public page's picture (pictures.tsx) asks its page's own endpoints, never the library's.

/** "/api/places?…" -> "/api/public/<key>/places?…"; anything else (the base map) as it is. */
export function scoped(url: string, page: string): string {
  return url.startsWith("/api/") ? `/api/public/${encodeURIComponent(page)}/${url.slice(5)}` : url;
}
