import { request } from "./apiClient";
import type { SessionUser } from "../types";

export const sessionService = {
  current: () => request<SessionUser>("/api/me"),
  guestLogin: () => request<SessionUser>("/api/login/guest", { method: "POST" }),
  logout: () => request<{ ok: boolean }>("/api/logout", { method: "POST" }),
};
