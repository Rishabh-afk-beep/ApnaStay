import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { onOpenCookieSettings } from "../../lib/cookieConsent";

const COOKIE_CONSENT_KEY = "nmc_cookie_consent";

const ANALYTICS_ID = "G-E71Q1LTXJQ";

function setAnalyticsDisabled(disabled: boolean) {
  (window as unknown as Record<string, unknown>)[`ga-disable-${ANALYTICS_ID}`] = disabled;
}

function disableAnalytics() {
  setAnalyticsDisabled(true);
  // Remove what Google Analytics stored before the visitor changed their mind
  const domain = window.location.hostname.replace(/^www\./, "");
  for (const cookie of document.cookie.split("; ")) {
    const name = cookie.split("=")[0];
    if (!name.startsWith("_ga")) continue;
    const expired = `${name}=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/`;
    document.cookie = expired;
    document.cookie = `${expired}; domain=.${domain}`;
  }
}

function enableAnalytics() {
  const id = ANALYTICS_ID;
  setAnalyticsDisabled(false);
  if (document.getElementById("nmc-analytics")) return;
  const analytics = window as Window & { dataLayer?: unknown[] };
  const queue = analytics.dataLayer ??= [];
  function gtag(_command: string, _value: Date | string) {
    // The Google tag consumes arguments objects from its command queue.
    // eslint-disable-next-line prefer-rest-params -- gtag expects an Arguments command.
    queue.push(arguments);
  }
  gtag("js", new Date());
  gtag("config", id);
  const script = document.createElement("script");
  script.id = "nmc-analytics";
  script.async = true;
  script.src = "https://www.googletagmanager.com/gtag/js?id=" + id;
  document.head.appendChild(script);
}

export function CookieConsent() {
  const [visible, setVisible] = useState(false);

  useEffect(() => onOpenCookieSettings(() => setVisible(true)), []);

  useEffect(() => {
    const consent = localStorage.getItem(COOKIE_CONSENT_KEY);
    if (consent === "accepted") enableAnalytics();
    if (consent !== "accepted" && consent !== "declined") {
      // Show banner after a short delay so it doesn't flash on first paint
      const timer = setTimeout(() => setVisible(true), 1500);
      return () => clearTimeout(timer);
    }
  }, []);

  const handleAccept = () => {
    localStorage.setItem(COOKIE_CONSENT_KEY, "accepted");
    enableAnalytics();
    setVisible(false);
  };

  const handleDecline = () => {
    localStorage.setItem(COOKIE_CONSENT_KEY, "declined");
    disableAnalytics();
    setVisible(false);
  };

  if (!visible) return null;

  return (
    <div
      className="fixed bottom-0 left-0 right-0 z-[9999] animate-slideUp"
      style={{ pointerEvents: "auto" }}
    >
      <div
        className="mx-auto max-w-4xl px-4 pb-4 sm:px-6"
      >
        <div
          className="flex flex-col sm:flex-row items-start sm:items-center gap-4 rounded-2xl p-5 sm:p-6"
          style={{
            background: "rgba(15, 23, 42, 0.95)",
            backdropFilter: "blur(20px)",
            border: "1px solid rgba(255,255,255,0.1)",
            boxShadow: "0 -4px 30px rgba(0,0,0,0.3)",
          }}
        >
          {/* Icon + Text */}
          <div className="flex items-start gap-3 flex-1 min-w-0">
            <span className="text-2xl shrink-0 mt-0.5">🍪</span>
            <div>
              <p className="text-sm font-bold text-white">We use cookies</p>
              <p className="mt-1 text-xs leading-relaxed text-slate-300">
                We use essential cookies for sign-in and, only if you accept, Google Analytics to understand how NearMyColleges is used.
                No advertising cookies.{" "}
                <Link
                  to="/privacy-policy#cookies"
                  className="font-bold text-amber-400 underline underline-offset-2 transition-colors hover:text-amber-300"
                >
                  Learn more
                </Link>
              </p>
            </div>
          </div>

          {/* Buttons */}
          <div className="flex items-center gap-2 shrink-0 w-full sm:w-auto">
            <button
              onClick={handleDecline}
              className="flex-1 sm:flex-none rounded-full px-5 py-2.5 text-xs font-bold text-slate-300 transition-all hover:text-white"
              style={{
                background: "rgba(255,255,255,0.08)",
                border: "1px solid rgba(255,255,255,0.15)",
              }}
            >
              Decline
            </button>
            <button
              onClick={handleAccept}
              className="flex-1 sm:flex-none rounded-full px-6 py-2.5 text-xs font-black text-white transition-all hover:scale-105 active:scale-95"
              style={{
                background: "var(--gradient-amber)",
              }}
            >
              Accept All
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
