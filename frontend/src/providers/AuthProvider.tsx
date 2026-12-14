import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, type ReactNode, use, useCallback, useEffect, useMemo, useState } from "react";

import { authApi } from "@/api/endpoints";
import { setUnauthorizedHandler, tokenStorage } from "@/lib/api";
import type { TokenResponse, User } from "@/types/api";

interface AuthContextValue {
  user: User | undefined;
  isLoading: boolean;
  isAuthenticated: boolean;
  signIn: (response: TokenResponse) => void;
  signOut: () => void;
  setUser: (user: User) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const [token, setToken] = useState(() => tokenStorage.get());

  const { data: user, isLoading } = useQuery({
    queryKey: ["me", token],
    queryFn: authApi.me,
    enabled: Boolean(token),
    staleTime: 5 * 60_000,
    retry: false,
  });

  const signOut = useCallback(() => {
    tokenStorage.clear();
    setToken(null);
    client.clear();
  }, [client]);

  useEffect(() => setUnauthorizedHandler(signOut), [signOut]);

  const signIn = useCallback(
    (response: TokenResponse) => {
      tokenStorage.set(response.access_token);
      client.setQueryData(["me", response.access_token], response.user);
      setToken(response.access_token);
    },
    [client],
  );

  const setUser = useCallback((next: User) => client.setQueryData(["me", token], next), [client, token]);

  const value = useMemo(
    () => ({
      user,
      isLoading: Boolean(token) && isLoading,
      isAuthenticated: Boolean(token && user),
      signIn,
      signOut,
      setUser,
    }),
    [user, token, isLoading, signIn, signOut, setUser],
  );

  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth() {
  const context = use(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}
