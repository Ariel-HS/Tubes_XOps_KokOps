import axios from "axios";

// Runtime environment (from env-config.js) takes precedence over build-time Vite variables
declare global {
  interface Window {
    ENV?: {
      VITE_API_BASE_URL?: string;
      VITE_SUPERSET_URL?: string;
      VITE_SUPERSET_DASHBOARD_ID?: string;
      VITE_SUPERSET_CHART_ID?: string;
      VITE_ENABLE_MOCK_DATA?: string;
    };
  }
}

// Changed from inference-service (8001) to ml-engine (8004)
const API_BASE_URL =
  window.ENV?.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_BASE_URL ||
  "http://localhost:8004";

export interface PredictionResponse {
  product_id: string;
  signal: "BUY" | "SELL" | "HOLD";
  confidence: number;
  price: number;
  sma_short: number;
  sma_long: number;
  model_version: string;
  candle_count: number;
  timestamp: string;
}

export interface HealthResponse {
  status: string;
  service: string;
  db_connected: boolean;
}

export interface ConfigResponse {
  sma_short_window: number;
  sma_long_window: number;
  min_candles_required: number;
  model_version: string;
  default_product_id: string;
}

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    "Content-Type": "application/json",
  },
});

export const api = {
  async getPrediction(productId?: string): Promise<PredictionResponse> {
    const params = productId ? { product_id: productId } : {};
    const response = await client.get<PredictionResponse>("/predict", {
      params,
    });
    return response.data;
  },

  async getHealth(): Promise<HealthResponse> {
    const response = await client.get<HealthResponse>("/health");
    return response.data;
  },

  async getConfig(): Promise<ConfigResponse> {
    const response = await client.get<ConfigResponse>("/config");
    return response.data;
  },
};

export function getSignalColor(signal: string): string {
  switch (signal) {
    case "BUY":
      return "#22c55e";
    case "SELL":
      return "#ef4444";
    case "HOLD":
      return "#f59e0b";
    default:
      return "#6b7280";
  }
}

export function getSignalBgColor(signal: string): string {
  switch (signal) {
    case "BUY":
      return "rgba(34, 197, 94, 0.1)";
    case "SELL":
      return "rgba(239, 68, 68, 0.1)";
    case "HOLD":
      return "rgba(245, 158, 11, 0.1)";
    default:
      return "rgba(107, 114, 128, 0.1)";
  }
}
