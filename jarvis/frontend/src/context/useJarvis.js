import { createContext, useContext } from 'react';

export const JarvisContext = createContext(undefined);

export function useJarvis() {
  const context = useContext(JarvisContext);
  if (context === undefined) {
    throw new Error('useJarvis must be used within a JarvisProvider');
  }
  return context;
}
