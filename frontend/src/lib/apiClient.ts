import axios, { AxiosError, type AxiosInstance } from "axios";
import { API_BASE_URL, AUTH_TOKEN_STORAGE_KEY } from "./config";
import type {
  AskMatchResponse,
  AuthResponse,
  BallsListResponse,
  ChatHistoryResponse,
  ChatMessage,
  LeaderboardResponse,
  MatchAnalyticsResponse,
  MatchesListResponse,
  PredictionBucket,
  PredictionRecord,
  SimulateRequest,
  SimulateResponse,
  User,
} from "../types/api";

export interface ApiErrorInfo {
  status: number;
  message: string;
  retryAfterSeconds?: number;
}

export function extractApiError(error: unknown): ApiErrorInfo {
  if (axios.isAxiosError(error)) {
    const err = error as AxiosError<{ detail?: string | Array<{ msg?: string }> }>;
    const status = err.response?.status ?? 0;
    const retryHeader = err.response?.headers?.["retry-after"];
    const retryAfterSeconds = retryHeader ? Number.parseInt(String(retryHeader), 10) : undefined;
    const detail = err.response?.data?.detail;
    let message = "Network error — please check that the backend API is running.";
    if (typeof detail === "string" && detail.trim()) {
      message = detail;
    } else if (Array.isArray(detail) && detail.length > 0 && detail[0]?.msg) {
      message = detail[0].msg;
    } else if (err.message && status > 0) {
      message = err.message;
    }
    return {
      status,
      message,
      retryAfterSeconds: Number.isFinite(retryAfterSeconds) ? retryAfterSeconds : undefined,
    };
  }
  if (error instanceof Error) {
    return { status: 0, message: error.message };
  }
  return { status: 0, message: "An unexpected error occurred." };
}

export function createApiClient(
  baseURL: string = API_BASE_URL,
  getToken: () => string | null = () => {
    try {
      return window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
    } catch {
      return null;
    }
  },
): AxiosInstance {
  const client = axios.create({
    baseURL,
    timeout: 12000,
    headers: { "Content-Type": "application/json" },
  });

  client.interceptors.request.use((config) => {
    const token = getToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  });

  return client;
}

export const http = createApiClient();

export const api = {
  async health(): Promise<{ status: string }> {
    const { data } = await http.get<{ status: string }>("/api/health");
    return data;
  },

  async signup(payload: { email: string; password: string; name: string }): Promise<AuthResponse> {
    const { data } = await http.post<AuthResponse>("/api/auth/signup", payload);
    return data;
  },

  async login(payload: { email: string; password: string }): Promise<AuthResponse> {
    const { data } = await http.post<AuthResponse>("/api/auth/login", payload);
    return data;
  },

  async me(): Promise<User> {
    const { data } = await http.get<User>("/api/auth/me");
    return data;
  },

  async listMatches(): Promise<MatchesListResponse> {
    const { data } = await http.get<MatchesListResponse>("/api/matches");
    return data;
  },

  async getMatchBalls(matchId: string, since: number = 0): Promise<BallsListResponse> {
    const { data } = await http.get<BallsListResponse>(`/api/matches/${encodeURIComponent(matchId)}/balls`, {
      params: { since },
    });
    return data;
  },

  async getMatchAnalytics(matchId: string, innings?: number): Promise<MatchAnalyticsResponse> {
    const { data } = await http.get<MatchAnalyticsResponse>(
      `/api/matches/${encodeURIComponent(matchId)}/analytics`,
      { params: innings ? { innings } : undefined },
    );
    return data;
  },

  async submitPrediction(
    matchId: string,
    payload: { innings: number; over: number; bucket: PredictionBucket },
  ): Promise<PredictionRecord> {
    const { data } = await http.post<PredictionRecord>(
      `/api/matches/${encodeURIComponent(matchId)}/predictions`,
      payload,
    );
    return data;
  },

  async getMyPredictions(matchId: string): Promise<{ match_id: string; predictions: PredictionRecord[] }> {
    const { data } = await http.get<{ match_id: string; predictions: PredictionRecord[] }>(
      `/api/matches/${encodeURIComponent(matchId)}/predictions/me`,
    );
    return data;
  },

  async getLeaderboard(matchId: string): Promise<LeaderboardResponse> {
    const { data } = await http.get<LeaderboardResponse>(
      `/api/matches/${encodeURIComponent(matchId)}/leaderboard`,
    );
    return data;
  },

  async getChatHistory(matchId: string, limit: number = 60): Promise<ChatHistoryResponse> {
    const { data } = await http.get<ChatHistoryResponse>(
      `/api/matches/${encodeURIComponent(matchId)}/chat`,
      { params: { limit } },
    );
    return data;
  },

  async sendChatMessage(matchId: string, text: string): Promise<ChatMessage> {
    const { data } = await http.post<ChatMessage>(
      `/api/matches/${encodeURIComponent(matchId)}/chat`,
      { text },
    );
    return data;
  },

  async askMatch(matchId: string, question: string): Promise<AskMatchResponse> {
    const { data } = await http.post<AskMatchResponse>(
      `/api/matches/${encodeURIComponent(matchId)}/ask`,
      { question },
    );
    return data;
  },

  async simulate(matchId: string, payload: SimulateRequest = {}): Promise<SimulateResponse> {
    const { data } = await http.post<SimulateResponse>(
      `/api/matches/${encodeURIComponent(matchId)}/simulate`,
      payload,
    );
    return data;
  },
};
