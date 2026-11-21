import { useCallback, useEffect, useState } from "react";

import { ApiError } from "../services/apiClient";
import { sessionService } from "../services/sessionService";
import type { SessionUser } from "../types";

export function useSession() {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    sessionService.current()
      .then((session) => {
        if (active) setUser(session);
      })
      .catch((reason: unknown) => {
        if (active && (!(reason instanceof ApiError) || reason.status !== 401)) {
          setError(reason instanceof Error ? reason.message : "Could not load your local session.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async () => {
    const session = await sessionService.guestLogin();
    setUser(session);
    setError(null);
  }, []);

  const logout = useCallback(async () => {
    await sessionService.logout();
    setUser(null);
  }, []);

  return { user, loading, error, login, logout };
}
