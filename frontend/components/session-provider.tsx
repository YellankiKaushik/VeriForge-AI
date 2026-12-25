"use client";

import { createContext, useContext, useMemo, useState } from "react";
import { api, setCsrfToken } from "@/lib/api";

type SessionContextValue = {
  canMutate: boolean;
  login: (secret: string) => Promise<void>;
  logout: () => Promise<void>;
};

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [canMutate, setCanMutate] = useState(false);
  const value = useMemo<SessionContextValue>(
    () => ({
      canMutate,
      async login(secret) {
        await api.login(secret);
        setCanMutate(true);
      },
      async logout() {
        await api.logout();
        setCsrfToken(null);
        setCanMutate(false);
      },
    }),
    [canMutate],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession() {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession must be used inside SessionProvider");
  return value;
}
