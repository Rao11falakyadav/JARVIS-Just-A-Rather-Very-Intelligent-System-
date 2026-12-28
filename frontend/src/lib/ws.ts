import { getStoredToken } from "./api";

export interface WsEvent {
  type: string;
  ts?: string;
  data: Record<string, unknown>;
}

export class JarvisWsClient {
  private ws: WebSocket | null = null;
  private reconnectTimer: number | null = null;
  private closedManually = false;
  private listeners: Set<(event: WsEvent) => void> = new Set();
  private statusListeners: Set<(connected: boolean) => void> = new Set();

  onEvent(cb: (event: WsEvent) => void): () => void {
    this.listeners.add(cb);
    return () => this.listeners.delete(cb);
  }

  onStatus(cb: (connected: boolean) => void): () => void {
    this.statusListeners.add(cb);
    return () => this.statusListeners.delete(cb);
  }

  connect(): void {
    this.closedManually = false;
    const token = getStoredToken();
    if (!token) return;
    if (this.ws && (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING)) {
      return;
    }
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${proto}//${window.location.host}/ws?token=${encodeURIComponent(token)}`;
    const ws = new WebSocket(url);
    this.ws = ws;

    ws.onopen = () => {
      this.statusListeners.forEach((fn) => fn(true));
    };

    ws.onmessage = (evt) => {
      try {
        const parsed = JSON.parse(evt.data) as WsEvent;
        this.listeners.forEach((fn) => fn(parsed));
      } catch {
        // ignore malformed frame
      }
    };

    ws.onclose = () => {
      this.statusListeners.forEach((fn) => fn(false));
      if (!this.closedManually && getStoredToken()) {
        this.reconnectTimer = window.setTimeout(() => this.connect(), 3000);
      }
    };

    ws.onerror = () => {
      ws.close();
    };
  }

  disconnect(): void {
    this.closedManually = true;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    this.statusListeners.forEach((fn) => fn(false));
  }
}

export const wsClient = new JarvisWsClient();
