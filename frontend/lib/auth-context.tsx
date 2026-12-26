
"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import {
  refreshSessionAccessToken,
  setSessionAccessToken,
  subscribeToAccessToken,
} from "./session";

interface AuthContextType {
  accessToken: string | null;
  setAccessToken: (token: string | null) => void;
  isLoading: boolean;
}

const AuthContext =
  createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [accessToken, updateAccessToken] =
    useState<string | null>(null);

  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;

    const unsubscribe = subscribeToAccessToken((token) => {
      if (isMounted) {
        updateAccessToken(token);
      }
    });

    async function restoreSession() {
      try {
        await refreshSessionAccessToken();
      } catch {
        // The session manager handles failures without clearing newer sessions.
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    restoreSession();

    return () => {
      isMounted = false;
      unsubscribe();
    };
  }, []);

  function setAccessToken(token: string | null) {
    setSessionAccessToken(token);
  }

  return (
    <AuthContext.Provider
      value={{
        accessToken,
        setAccessToken,
        isLoading,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error(
      "useAuth must be used inside AuthProvider"
    );
  }

  return context;
}
