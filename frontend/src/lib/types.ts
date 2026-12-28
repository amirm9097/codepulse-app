export type Theme = "dark" | "light" | "system";
export type Language = "en" | "fa";

export type Profile = {
  display_name: string;
  bio: string;
  country: string;
  timezone: string;
  preferred_language: Language;
  theme: Theme;
  avatar_url: string | null;
  notify_reviews: boolean;
  notify_goals: boolean;
  notify_contests: boolean;
  notify_email: boolean;
  privacy_show_profile: boolean;
  privacy_show_stats: boolean;
  is_public: boolean;
  public_token: string;
  public_path: string | null;
  onboarding_completed: boolean;
};

export type HeadlineStats = {
  solved: number;
  profile_solved: number | null;
  tracked: number;
  solved_this_week: number;
  current_rating: number | null;
  rating_platform: string | null;
  max_rating: number | null;
  streak: number;
};

export type User = {
  id: number;
  username: string;
  email: string;
  date_joined: string;
  profile: Profile;
  stats: HeadlineStats;
};

export type Page<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export type ProblemStatus = "solved" | "attempted" | "unsolved" | "needs_review";
export type Difficulty = "unknown" | "easy" | "medium" | "hard";
export type Platform = "codeforces" | "codechef" | "atcoder" | "leetcode" | "quera" | "custom";

export type ProblemAttempt = {
  id: number;
  outcome: "solved" | "partial" | "failed";
  duration_minutes: number | null;
  note: string;
  created_at: string;
};

export type Problem = {
  id: number;
  title: string;
  platform: Platform;
  external_id: string;
  url: string;
  difficulty: Difficulty;
  rating: number | null;
  status: ProblemStatus;
  topics: string[];
  is_bookmarked: boolean;
  personal_notes: string;
  solving_time_minutes: number | null;
  source: "manual" | "import" | "sync";
  solved_at: string | null;
  created_at: string;
  updated_at: string;
  attempts: ProblemAttempt[];
  attempts_count: number;
  last_attempt_at: string | null;
};

export type Goal = {
  id: number;
  title: string;
  description: string;
  category: "practice" | "rating" | "topic" | "contest" | "review" | "general";
  topic: string;
  target_value: number;
  current_value: number;
  track_solved_total: boolean;
  deadline: string | null;
  reminder: boolean;
  status: "active" | "completed" | "archived";
  completed_at: string | null;
  progress_percent: number;
  days_left: number | null;
  logs: { id: number; amount: number; note: string; created_at: string }[];
  created_at: string;
  updated_at: string;
};

export type Review = {
  id: number;
  problem: number;
  problem_title: string;
  problem_difficulty: Difficulty;
  problem_topics: string[];
  due_at: string;
  interval_days: number;
  ease_factor: number;
  repetitions: number;
  priority: "low" | "medium" | "high";
  last_rating: "" | "again" | "hard" | "good" | "easy";
  is_due: boolean;
  events: { id: number; rating: string; reviewed_at: string; interval_days: number }[];
  created_at: string;
};

export type ContestProblem = { id: number; name: string; external_id: string; solved: boolean };

export type Contest = {
  id: number;
  name: string;
  platform: string;
  external_id: string;
  url: string;
  start_at: string;
  end_at: string | null;
  status: "upcoming" | "completed" | "missed";
  rank: number | null;
  rating_before: number | null;
  rating_after: number | null;
  rating_change: number | null;
  solved_count: number;
  total_problems: number;
  notes: string;
  reminder: boolean;
  problems: ContestProblem[];
  created_at: string;
  updated_at: string;
};

export type RatingPoint = {
  id?: number;
  platform: string;
  contest?: number | null;
  rating: number;
  rank: number | null;
  recorded_at: string;
  date?: string;
};

export type ExternalContest = {
  name: string;
  platform: string;
  external_id: string;
  url: string;
  start_at: string;
  duration_minutes: number;
  kind: string;
};

export type Notification = {
  id: number;
  kind: "review" | "goal" | "contest" | "sync" | "system";
  title: string;
  message: string;
  url: string;
  is_read: boolean;
  created_at: string;
};

export type Integration = {
  id: number;
  platform: string;
  platform_label: string;
  handle: string;
  status: "connected" | "pending" | "error" | "disconnected";
  verified: boolean;
  verified_at: string | null;
  last_synced_at: string | null;
  last_error: string;
  auto_sync: boolean;
  metadata: Record<string, string | number | null>;
  last_sync: SyncRecord | null;
  created_at: string;
  updated_at: string;
};

export type SyncRecord = {
  id: number;
  status: "success" | "partial" | "failed";
  message: string;
  problems_created: number;
  problems_updated: number;
  ratings_created: number;
  contests_synced: number;
  duration_ms: number;
  created_at: string;
};

export type CatalogItem = {
  platform: string;
  label: string;
  official_api: boolean;
  sync: boolean;
  manual_import: boolean;
  color: string;
  docs: string;
  note: string;
  connected: boolean;
};

export type Overview = {
  generated_at: string;
  stats: {
    tracked: number;
    solved: number;
    profile_solved: number | null;
    attempted: number;
    unsolved: number;
    needs_review: number;
    bookmarked: number;
    solved_this_week: number;
    streak: number;
    current_rating: number | null;
    rating_platform: string | null;
    max_rating: number | null;
    reviews_due: number;
    active_goals: number;
  };
  weekly_activity: { date: string; count: number }[];
  monthly_progress: { month: string; count: number }[];
  heatmap: { date: string; count: number }[];
  rating_history: { date: string; rating: number; platform: string; rank: number | null }[];
  solved_by_rating: { rating: number; count: number }[];
  unrated_solved: number;
  topics: { topic: string; total: number; solved: number; attempted: number; unsolved: number; rate: number }[];
  recent_activity: {
    type: "solved" | "attempt" | "goal" | "review";
    title: string;
    problem_id?: number;
    goal_id?: number;
    outcome?: string;
    rating?: string;
    amount?: number;
    at: string;
    problem_title?: string | null;
  }[];
  upcoming_contests: {
    id: number;
    name: string;
    platform: string;
    start_at: string;
    url: string;
    reminder: boolean;
  }[];
  active_goals: {
    id: number;
    title: string;
    current_value: number;
    target_value: number;
    progress_percent: number;
    deadline: string | null;
    category: string;
  }[];
  recommendations: {
    id: number;
    title: string;
    difficulty: Difficulty;
    platform: string;
    topic: string;
    topic_rate: number | null;
    reason: string;
  }[];
  has_data: boolean;
};

export type Analytics = {
  generated_at: string;
  totals: {
    tracked: number;
    solved: number;
    profile_solved: number | null;
    attempted: number;
    unsolved: number;
    needs_review: number;
    bookmarked: number;
    attempts: number;
    contests: number;
    reviews_completed: number;
  };
  acceptance_rate: number | null;
  solving_time: { average: number | null; median: number | null; samples: number };
  weekly_activity: { date: string; count: number }[];
  monthly_progress: { month: string; count: number }[];
  heatmap: { date: string; count: number }[];
  difficulty: { difficulty: Difficulty; total: number; solved: number; attempted: number; rate: number }[];
  topics: { topic: string; total: number; solved: number; attempted: number; unsolved: number; rate: number }[];
  rating_history: { date: string; rating: number; platform: string; rank: number | null }[];
  solved_by_rating: { rating: number; count: number }[];
  unrated_solved: number;
  rating: { current: number | null; best: number | null; platform: string | null };
  insights: (
    | { kind: "strength" | "weakness"; topic: string; rate: number; solved: number; total: number }
    | { kind: "average_time"; minutes: number }
    | { kind: "reviews_due"; count: number }
  )[];
  average_rating_change: number | null;
};

export type PlanReason = "review_due" | "weak_topic" | "target_rating";

export type PlanItem = {
  kind: "review" | "problem";
  problem_id: number;
  title: string;
  platform: string;
  url: string;
  difficulty: Difficulty;
  rating: number | null;
  topics: string[];
  reason: PlanReason;
  topic: string;
  due_at?: string;
};

export type DailyPlan = {
  date: string;
  generated_at: string;
  current_rating: number;
  target_rating: number;
  reviews_due: number;
  size: number;
  items: PlanItem[];
};

export type PublicProfile = {
  display_name: string;
  avatar_url: string | null;
  bio: string;
  country: string;
  joined: string | null;
  stats: {
    solved: number;
    synced_solved: number;
    solved_this_week: number;
    streak: number;
    current_rating: number | null;
    rating_platform: string | null;
    max_rating: number | null;
    profile_solved: number | null;
    topics: { topic: string; rate: number; total: number }[];
  } | null;
  generated_at: string;
};

export type Group = {
  id: number;
  name: string;
  avatar_url: string | null;
  code: string;
  member_count: number;
  is_owner: boolean;
  created_at: string;
};

export type LeaderboardRow = {
  user_id: number;
  display_name: string;
  avatar_url: string | null;
  solved: number;
  streak: number;
  solved_this_week: number;
  current_rating: number | null;
  max_rating: number | null;
  is_me: boolean;
};

export type GroupLeaderboard = { group: Group; rows: LeaderboardRow[] };

export type DailyStageItem = {
  id: number;
  stage: "workout" | "challenger" | "bonus";
  stage_label: string;
  problem_id: number | null;
  title: string;
  url: string;
  platform: string;
  rating: number | null;
  difficulty: Difficulty;
  topics: string[];
  topic: string;
  reason: string;
  reason_text: string;
  status: "pending" | "completed" | "skipped";
  completed_at: string | null;
  points: number;
};

export type DailyToday = {
  date: string;
  rating: number | null;
  rating_source: string | null;
  profile_solved: number | null;
  stages: DailyStageItem[];
  progress: { required_completed: number; required_total: number; bonus_completed: boolean };
  history: { date: string; required_completed: number; required_total: number; bonus_completed: boolean }[];
  solved_today: number;
  practice_goals: { id: number; title: string; current_value: number; target_value: number }[];
  upcoming_contests: { id: number; name: string; start_at: string; url: string }[];
};

export type LearningPathSummary = {
  slug: string;
  title: string;
  description: string;
  level: "beginner" | "intermediate" | "advanced";
  estimated_hours: number;
  topic_count: number;
  completed: number;
  percent: number;
  enrollment_status: string | null;
  recommended_reason: string;
};

export type LearningTopic = {
  slug: string;
  title: string;
  summary: string;
  content: string;
  objectives: string[];
  code_example: string;
  complexity: string;
  practice_tag: string;
  practice_links: string[];
  order: number;
  state: "not_started" | "learning" | "practicing" | "proficient" | "mastered";
  opened: boolean;
  checkpoint_passed: boolean;
  practice_solved: number;
  prerequisites: { slug: string; title: string; path_slug: string; completed: boolean }[];
  ready: boolean;
};

export type LearningPathDetail = Omit<LearningPathSummary, "topic_count" | "recommended_reason"> & {
  topics: LearningTopic[];
  total: number;
};

export type Recap = {
  kind: "weekly" | "monthly";
  label: string;
  start: string;
  end: string;
  timezone: string;
  solved: number;
  attempted: number;
  failed_attempts: number;
  acceptance: number | null;
  rating: { change: number | null; start: number | null; end: number | null; contests: number };
  contests: { count: number; best_rank: number | null };
  stages: { workout: number; challenger: number; bonus: number };
  topics: { topic: string; count: number }[];
  strongest_topics: { topic: string; count: number }[];
  improved_topics: { topic: string; count: number; previous: number }[];
  learning: { topics_completed: number };
  competition: { battles_played: number; battles_won: number; trophies: number };
  personal_records: { best_rating: number | null; best_contests_rank: number | null; longest_streak_days: number; total_solved: number };
  previous: { solved: number; attempted: number; acceptance: number | null; rating_change: number | null };
  change: { solved: number; attempted: number; acceptance: number | null };
  has_data: boolean;
};

export type Battle = {
  id: number;
  kind: "direct" | "matchmaking";
  status: "pending" | "accepted" | "ready" | "running" | "finished" | "declined" | "cancelled" | "expired";
  player1: { id: number; display_name: string; competitive_rating: number };
  player2: { id: number; display_name: string; competitive_rating: number };
  winner_id: number | null;
  result: string;
  problem_external_id: string;
  problem_title: string;
  problem_url: string;
  problem_rating: number | null;
  problem_topics: string[];
  p1_delta: number;
  p2_delta: number;
  expires_at: string | null;
  started_at: string | null;
  ends_at: string | null;
  finished_at: string | null;
  created_at: string;
};

export type TournamentSummary = {
  id: number;
  name: string;
  slug: string;
  description: string;
  format: "standard" | "elimination" | "ranked";
  status: string;
  max_players: number;
  qualification_rounds: number;
  qualifiers: number;
  round_minutes: number;
  registration_deadline: string;
  starts_at: string;
  current_round: number;
  registered: boolean;
};

export type TournamentMatch = {
  id: number;
  stage: "qualification" | "knockout" | "third_place";
  round: number;
  position: number;
  player1: number | null;
  player2: number | null;
  player1_name: string;
  player2_name: string;
  winner_id: number | null;
  problem_external_id: string;
  problem_title: string;
  problem_url: string;
  problem_rating: number | null;
  status: "scheduled" | "running" | "finished" | "bye";
  started_at: string | null;
  ends_at: string | null;
};

export type Standing = {
  user_id: number;
  display_name: string;
  seed: number;
  points: number;
  wins: number;
  losses: number;
  draws: number;
  buchholz: number;
  rank: number;
  rating_delta: number;
  final_rank: number | null;
};

export type TournamentDetail = {
  tournament: TournamentSummary;
  standings: Standing[];
  matches: TournamentMatch[];
  my_registration: {
    status: string;
    points: number;
    wins: number;
    losses: number;
    draws: number;
    seed: number;
    final_rank: number | null;
    rating_delta: number;
  } | null;
  trophies: Trophy[];
};

export type Trophy = {
  id: number;
  kind: "diamond" | "silver" | "bronze";
  kind_label: string;
  placement: number;
  tournament: number;
  tournament_name: string;
  points: number;
  awarded_at: string;
};

export type LeaderboardEntry = {
  rank: number;
  user_id: number;
  display_name: string;
  avatar_url: string;
  achievement_points: number;
  competitive_rating: number;
  solved: number;
  trophies: number;
  battles_won: number;
  daily_completed: number;
  learning_checkpoints: number;
  verified: boolean;
  is_me: boolean;
};

export type Leaderboard = {
  kind: string;
  period: string;
  formula: string;
  rows: LeaderboardEntry[];
  total_players: number;
};

export type TeamMember = { user_id: number; display_name: string; role: "owner" | "admin" | "member"; joined_at: string };
export type Team = {
  id: number;
  name: string;
  slug: string;
  description: string;
  avatar_url: string;
  visibility: "public" | "invite" | "code" | "private";
  join_code: string;
  owner_id: number;
  rating: number;
  wins: number;
  losses: number;
  members: TeamMember[];
  is_member: boolean;
  my_role: "owner" | "admin" | "member" | null;
};

export type TeamInvitation = {
  id: number;
  team: number;
  team_name: string;
  team_slug: string;
  from_name: string;
  status: string;
  expires_at: string;
};

export type TeamCompetition = {
  id: number;
  name: string;
  slug: string;
  description: string;
  mode: "scheduled" | "private";
  status: "registration" | "running" | "finished" | "cancelled";
  max_teams: number;
  problem_set: { external_id: string; title: string; url: string; rating: number | null }[];
  starts_at: string;
  ends_at: string;
  registration_deadline: string;
  registered_teams: number;
  my_team_registered: boolean;
};

export type ScoreRow = {
  rank: number;
  team_id: number;
  team_name: string;
  team_slug: string;
  solved: number;
  score: number;
  penalty_seconds: number;
};

export type NotificationPreferences = {
  daily: boolean;
  learning: boolean;
  competition: boolean;
  team: boolean;
  account: boolean;
  achievements: boolean;
  in_app: boolean;
  email: boolean;
  push: boolean;
  weekly_digest: boolean;
  monthly_digest: boolean;
  quiet_start: number | null;
  quiet_end: number | null;
  timezone: string;
};

export type VerificationChallenge = {
  id: number;
  handle: string;
  state: "pending" | "verified" | "expired" | "failed" | "cancelled";
  state_label: string;
  attempts: number;
  last_error: string;
  expires_at: string;
  verified_at: string | null;
  first_name_restored: boolean;
  created_at: string;
};

export type VerificationStatus = {
  challenge: VerificationChallenge | null;
  account: Integration | null;
  verified: boolean;
};

export type SearchResults = {
  query: string;
  problems: { id: number; title: string; status: string; platform: string }[];
  goals: { id: number; title: string; status: string }[];
  contests: { id: number; title: string; start_at: string }[];
};

export type WeakTopicProblem = {
  id: number;
  title: string;
  url: string;
  difficulty: Difficulty;
  rating: number | null;
  status: ProblemStatus;
  platform: string;
};

export type WeakTopic = {
  topic: string;
  total: number;
  solved: number;
  attempted: number;
  unsolved: number;
  rate: number;
  open: number;
  practice_url: string;
  problems: WeakTopicProblem[];
};

export type WeakTopicsReport = {
  generated_at: string;
  total_topics: number;
  weak_topics: WeakTopic[];
};

export type StreakDay = {
  date: string;
  count: number;
  frozen: boolean;
  active: boolean;
  future: boolean;
  freezeable: boolean;
};

export type StreakCalendar = {
  generated_at: string;
  today: string;
  week_start: string;
  weeks: number;
  current_streak: number;
  longest_streak: number;
  freezes_left: number;
  max_freezes: number;
  freeze_limit_days: number;
  freeze_window_days: number;
  days: StreakDay[];
  can_freeze: string[];
};

export type WeeklySummary = {
  generated_at: string;
  label: string;
  start: string;
  end: string;
  solved: number;
  previous_solved: number;
  change: number;
  attempted: number;
  failed_attempts: number;
  acceptance: number | null;
  acceptance_change: number | null;
  active_days: number;
  rating: { change: number | null; start: number | null; end: number | null; contests: number };
  contests: { count: number; best_rank: number | null };
  strongest_topics: { topic: string; count: number }[];
  goals: {
    id: number;
    title: string;
    category: string;
    current_value: number;
    target_value: number;
    progress_percent: number;
    week_delta: number;
    deadline: string | null;
  }[];
  has_data: boolean;
};
