import { useCallback, useState } from "react";

export function useToast() {
  const [message, setMessage] = useState<string | null>(null);
  const show = useCallback((nextMessage: string) => setMessage(nextMessage), []);
  const dismiss = useCallback(() => setMessage(null), []);
  return { message, show, dismiss };
}
