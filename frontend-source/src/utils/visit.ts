type NavigatorWithPrivacy = Navigator & {
  globalPrivacyControl?: boolean;
};

/**
 * Send one anonymous page-view ping.
 *
 * The payload is intentionally empty: the backend only records the country
 * and the date. No cookie, referrer, path, or visitor identifier is sent.
 */
export function trackPageView(): void {
  if (typeof navigator === 'undefined') return;
  const dnt = navigator.doNotTrack;
  if (dnt === '1' || dnt === 'yes') return;
  if ((navigator as NavigatorWithPrivacy).globalPrivacyControl) return;
  if (navigator.webdriver) return;

  const body = '{}';
  let sent = false;
  try {
    sent = navigator.sendBeacon(
      '/tips_api/visit/',
      new Blob([body], { type: 'application/json' }),
    );
  } catch {
    sent = false;
  }

  if (!sent) {
    fetch('/tips_api/visit/', {
      method: 'POST',
      body,
      headers: { 'Content-Type': 'application/json' },
      keepalive: true,
    }).catch(() => undefined);
  }
}
