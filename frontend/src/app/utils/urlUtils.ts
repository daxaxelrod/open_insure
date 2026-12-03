const SAFE_PROTOCOLS = new Set(["http:", "https:"]);

/**
 * Returns `url` only if it is an absolute http(s) URL, otherwise undefined.
 *
 * Use for any user-supplied link rendered into `href` (profile social links,
 * etc.). React 18 still renders `javascript:` URLs, so without this a user
 * could store `javascript:...` as e.g. their LinkedIn URL and run script in
 * the session of anyone who clicks it on their public profile.
 */
export function safeExternalUrl(url?: string | null): string | undefined {
    if (!url) return undefined;
    const trimmed = url.trim();
    // Bare domains ("linkedin.com/in/x") used to render as broken relative
    // links; treat them as https.
    const withScheme = /^[a-z][a-z0-9+.-]*:/i.test(trimmed)
        ? trimmed
        : `https://${trimmed}`;
    try {
        const parsed = new URL(withScheme);
        return SAFE_PROTOCOLS.has(parsed.protocol) ? parsed.href : undefined;
    } catch {
        return undefined;
    }
}
