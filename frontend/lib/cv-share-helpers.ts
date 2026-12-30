import type { ShareState } from "@/lib/cv-api";

export function isShareActive(
  share: ShareState | null | undefined,
): share is ShareState & { token: string } {
  return Boolean(share && share.enabled && share.token);
}

export function shareUrl(
  origin: string,
  token: string | null | undefined,
): string | null {
  if (!token) return null;
  return `${origin}/cv/public/${token}`;
}
