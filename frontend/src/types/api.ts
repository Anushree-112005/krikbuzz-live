export type UserRole = "fan" | "admin";

export interface User {
  id: string;
  email: string;
  name: string;
  role: UserRole;
  created_at: string;
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface MatchSummaryScore {
  batting_team: string;
  bowling_team: string;
  runs: number;
  wickets: number;
  legal_balls: number;
  overs: string;
  crr: number;
  rrr: number | null;
  recent_balls: string[];
}

export type MatchStatus = "scheduled" | "live" | "innings_break" | "completed";

export interface MatchSummary {
  id: string;
  title: string;
  team_a_name: string;
  team_a_short: string;
  team_b_name: string;
  team_b_short: string;
  venue: string;
  overs_limit: number;
  status: MatchStatus;
  current_innings: number;
  target: number | null;
  result_text: string | null;
  is_demo: boolean;
  latest_seq: number;
  score: MatchSummaryScore | null;
}

export interface MatchesListResponse {
  matches: MatchSummary[];
}

export type ExtraType = "none" | "wide" | "noball" | "bye" | "legbye";

export interface BallEventScore {
  batting_team: string;
  bowling_team: string;
  runs: number;
  wickets: number;
  legal_balls: number;
  overs: string;
  extras: number;
  crr: number;
  rrr: number | null;
  target: number | null;
  status: MatchStatus;
  result_text: string | null;
  recent_balls: string[];
}

export interface BallRecord {
  type: "ball";
  seq: number;
  matchId: string;
  innings: number;
  over: number;
  over_number: number;
  ball_in_over: number;
  over_label: string;
  batter_id: string;
  batter_name: string;
  non_striker_id: string;
  non_striker_name: string;
  bowler_id: string;
  bowler_name: string;
  runs_off_bat: number;
  extra_type: ExtraType;
  extra_runs: number;
  total_runs: number;
  is_legal: boolean;
  is_wicket: boolean;
  dismissal_type: string | null;
  dismissed_player_id: string | null;
  dismissed_player_name: string | null;
  commentary: string;
  commentary_source: "ai" | "fallback" | "admin" | string;
  momentum_delta: number;
  momentum_score: number;
  win_prob_batting: number;
  is_turning_point?: boolean;
  pulse_explanation?: string;
  score?: BallEventScore;
  created_at: string | null;
}

export interface BallsListResponse {
  balls: BallRecord[];
}

export interface BatterCardRow {
  player_id: string;
  name: string;
  runs: number;
  balls: number;
  fours: number;
  sixes: number;
  strike_rate: number;
  is_out: boolean;
  dismissal_type: string | null;
  on_strike: boolean;
  is_batting: boolean;
}

export interface BowlerCardRow {
  player_id: string;
  name: string;
  legal_balls: number;
  overs: string;
  maidens: number;
  runs_conceded: number;
  wickets: number;
  economy: number;
  wides: number;
  noballs: number;
}

export interface FallOfWicketRow {
  wicket: number;
  runs: number;
  overs: string;
  player_id: string;
  name: string;
  dismissal_type: string;
}

export interface MatchPulseSeriesPoint {
  seq: number;
  innings: number;
  over_number: number;
  over: number;
  ball_in_over: number;
  over_label: string;
  total_runs: number;
  runs_off_bat: number;
  extra_type: ExtraType;
  is_legal: boolean;
  is_wicket: boolean;
  momentum_delta: number;
  momentum_score: number;
  win_prob_batting: number;
  is_turning_point: boolean;
  explanation: string;
}

export interface OverSummaryRow {
  over_number: number;
  over: number;
  runs: number;
  wickets: number;
  legal_balls: number;
  dots: number;
  fours: number;
  sixes: number;
  momentum_delta: number;
  bucket: PredictionBucket;
  is_completed: boolean;
}

export interface MatchPulseAnalytics {
  is_official_stat: boolean;
  disclaimer: string;
  innings: number;
  current_momentum: number;
  momentum_label: string;
  win_prob_batting: number;
  win_prob_bowling: number;
  series: MatchPulseSeriesPoint[];
  turning_points: MatchPulseSeriesPoint[];
  over_summary: OverSummaryRow[];
}

export interface MatchAnalyticsResponse {
  match_id: string;
  title: string;
  status: MatchStatus;
  innings: number;
  batting_team: string;
  bowling_team: string;
  runs: number;
  wickets: number;
  legal_balls: number;
  overs: string;
  extras: {
    wides: number;
    noballs: number;
    byes: number;
    legbyes: number;
    total: number;
  };
  crr: number;
  rrr: number | null;
  target: number | null;
  result_text: string | null;
  recent_balls: string[];
  batting_card: BatterCardRow[];
  bowling_card: BowlerCardRow[];
  fall_of_wickets: FallOfWicketRow[];
  matchpulse: MatchPulseAnalytics;
  latest_seq: number;
  total_deliveries_recorded: number;
}

export type PredictionBucket = "0-5" | "6-10" | "11+";

export interface PredictionRecord {
  id: string;
  match_id: string;
  user_id: string;
  innings: number;
  over: number;
  bucket: PredictionBucket;
  actual_runs: number | null;
  is_correct: boolean | null;
  points_awarded: number;
  status: "pending" | "scored" | "void";
  created_at: string | null;
  scored_at: string | null;
}

export interface LeaderboardEntry {
  rank: number;
  user_id: string;
  name: string;
  total_points: number;
  correct_predictions: number;
  total_predictions: number;
  accuracy: number;
  current_streak: number;
}

export interface LeaderboardResponse {
  match_id: string;
  scoring_rules: {
    exact: number;
    adjacent: number;
    miss: number;
  };
  leaderboard: LeaderboardEntry[];
}

export interface ChatMessage {
  id: string;
  match_id: string;
  user_id: string;
  user_name: string;
  text: string;
  moderation_source: "rule" | "ai" | "rule_fallback" | string;
  created_at: string | null;
  seq?: number | null;
}

export interface ChatHistoryResponse {
  match_id: string;
  messages: ChatMessage[];
}

export interface AskMatchResponse {
  answer: string;
  grounded_facts: Record<string, unknown>;
  provider: string;
  used_fallback: boolean;
}

export interface SimulateRequest {
  count?: number;
  runs_off_bat?: number;
  extra_type?: ExtraType;
  extra_runs?: number;
  is_wicket?: boolean;
  dismissal_type?: string;
  dismissed_is_non_striker?: boolean;
  bowler_id?: string;
  commentary?: string;
}

export interface SimulateResponse {
  matchId: string;
  action: string;
  status: string;
  latest_seq: number;
  events: WsEvent[];
}

export interface WsChatEvent {
  type: "chat";
  seq: number;
  matchId: string;
  id: string;
  match_id: string;
  user_id: string;
  user_name: string;
  text: string;
  moderation_source: string;
  created_at: string | null;
}

export interface WsCommentaryUpdateEvent {
  type: "commentary_update";
  seq: number;
  matchId: string;
  delivery_id: string;
  ball_seq: number;
  commentary: string;
  commentary_source: "ai" | "fallback" | string;
}

export interface WsMatchStatusEvent {
  type: "match_status";
  seq: number;
  matchId: string;
  status: MatchStatus;
  innings?: number;
  target?: number | null;
  result_text?: string | null;
  message?: string;
}

export interface WsMatchResetEvent {
  type: "match_reset";
  seq: number;
  matchId: string;
  status: MatchStatus;
  innings: number;
  batting_team: string;
  bowling_team: string;
  message: string;
}

export interface WsPredictionScoredEvent {
  type: "prediction_scored";
  seq: number;
  matchId: string;
  innings: number;
  over: number;
  actual_runs: number;
  results: Array<{
    prediction_id: string;
    user_id: string;
    innings: number;
    over: number;
    predicted_bucket: PredictionBucket;
    actual_runs: number;
    actual_bucket: PredictionBucket;
    is_correct: boolean;
    points_awarded: number;
  }>;
}

export type WsEvent =
  | BallRecord
  | WsChatEvent
  | WsCommentaryUpdateEvent
  | WsMatchStatusEvent
  | WsMatchResetEvent
  | WsPredictionScoredEvent
  | { type: "pong" }
  | { type: "error"; detail: string };
