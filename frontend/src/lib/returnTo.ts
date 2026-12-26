import type { Location } from "react-router-dom";

type ReturnState = { from: string } | undefined;

/** Page to come back to after signing in, if there is one. Only ever a path on this site. */
export function returnPath(location: Location): string | undefined {
  const from: unknown = location.state?.from;
  return typeof from === "string" && /^\/(?![/\\])/.test(from) ? from : undefined;
}

/** Link state for a login link: remembers the current page, or passes on the page already remembered. */
export function loginState(location: Location): ReturnState {
  const isLoginPage = /^\/(login|admin-login)(\/|$)/.test(location.pathname);
  const from = isLoginPage ? returnPath(location) : location.pathname + location.search;
  return from && from !== "/" ? { from } : undefined;
}
