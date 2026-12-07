// Normalised shapes. src/sources/football.ts maps your API's responses into these.
export interface Team { id: string; name: string; short: string; logo?: string }
export interface Player { id?: string; name: string; photo?: string }

export type MatchStatus = "scheduled" | "live" | "halftime" | "finished" | "postponed";

export interface Match {
  id: string;
  league: string;
  leagueName: string;
  round?: string;
  venue?: string;
  kickoff: string; // ISO UTC
  status: MatchStatus;
  minute?: number;
  home: Team;
  away: Team;
  homeGoals: number;
  awayGoals: number;
  rawEvents?: unknown[]; // API-Football events when the fixtures response already has them
}

export interface MatchEvent {
  id: string; // stable id for dedupe (matchId + minute + type + player)
  matchId: string;
  type: "goal" | "own_goal" | "penalty" | "red_card";
  minute: number;
  team: "home" | "away";
  player: Player;
  assist?: Player;
}

export interface StandingRow { rank: number; team: Team; played: number; points: number; goalDiff: number }
export interface PlayerInfo { nationality?: string; age?: number; position?: string; apps?: number; goals?: number; assists?: number }
export interface LeaderRow { rank: number; player: Player; team: Team; value: number; info?: PlayerInfo }

export interface NewsItem { id: string; source: string; title: string; summary: string; url: string; publishedAt: string }

export type PostKind = "goal" | "fulltime" | "fixtures" | "standings" | "scorers" | "assists" | "news" | "lineups" | "results_roundup" | "news_roundup" | "quiz" | "preview" | "potm" | "poll" | "bigmatch" | "compare" | "question" | "topic" | "breakdown";

export interface LineupPlayer { name: string; number?: number; pos?: string; grid?: string } // grid "row:col", row 1 = goalkeeper
export interface Lineup { team: Team; formation?: string; coach?: string; players: LineupPlayer[] }

export interface Captions { ku: string; ar: string; en: string; hashtags: string[] }

export interface Draft {
  kind: PostKind;
  key: string; // dedupe key, e.g. goal:<eventId>
  data: unknown; // template input
  context: string; // facts given to Gemini for the caption
}
