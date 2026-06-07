import React, { createContext, useContext, useState, ReactNode } from 'react';

export interface QueueInfo {
  numero_turno: number;           // posición de llegada
  tipo: string;
  posicion: number;
  estado: 'ESPERANDO' | 'LLAMADO' | 'ATENDIDO' | 'CANCELADO';
  turno_asignado?: number;        // turno grupo (solo disponible tras ATENDIDO)
  raciones_restantes?: number;
}

export interface UserData {
  sid: string;
  codigo: string;
  nombre: string;
  email: string;
  creditos_llevados: number;
  queue: QueueInfo | null;
}

interface UserContextType {
  user: UserData | null;
  setUser: (user: UserData | null) => void;
  setQueue: (queue: QueueInfo | null) => void;
}

const UserContext = createContext<UserContextType | undefined>(undefined);

export function UserProvider({ children }: { children: ReactNode }) {
  const [user, setUserState] = useState<UserData | null>(null);

  const setUser = (u: UserData | null) => setUserState(u);

  const setQueue = (queue: QueueInfo | null) => {
    setUserState(prev => prev ? { ...prev, queue } : prev);
  };

  return (
    <UserContext.Provider value={{ user, setUser, setQueue }}>
      {children}
    </UserContext.Provider>
  );
}

export function useUser() {
  const ctx = useContext(UserContext);
  if (!ctx) throw new Error('useUser must be used within a UserProvider');
  return ctx;
}
