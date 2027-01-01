export type Phase = 'cut' | 'maintenance' | 'bulk';

export interface MacroTotals {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
}

export interface MealComponent {
  name: string;
  quantity: number;
  unit: string;
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  source: 'staple' | 'usda' | 'manual';
  staple_id?: string | null;
}

export interface MealEntry {
  id: string;
  name: string;
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  source: 'staple' | 'usda' | 'manual';
  staple_id?: string | null;
  components?: MealComponent[];
  logged_at: string;
  notes?: string | null;
}

export interface DailyLog {
  date: string;
  meals: MealEntry[];
  totals: MacroTotals;
  phase: Phase;
  target_calorie_delta: number;
  calorie_target?: number | null;
  weight_lb?: number | null;
  weight_note?: string | null;
  steps?: number | null;
  calories_burned?: number | null;
  active_calories?: number | null;
  activity_source?: 'manual' | 'pixel_watch' | null;
  wearable_synced_at?: string | null;
  updated_at: string;
}

export interface DailySummary {
  date: string;
  phase: Phase;
  target_calorie_delta: number;
  calories_burned?: number | null;
  active_calories?: number | null;
  effective_calorie_target: number;
  consumed: MacroTotals;
  remaining_calories: number;
  protein_target_min: number;
  protein_target_max: number;
  remaining_protein_min: number;
  early_protein_g: number;
  early_anchor_hit: boolean;
  weight_lb?: number | null;
  steps?: number | null;
  meal_count: number;
}

export interface StapleItem {
  id: string;
  name: string;
  aliases: string[];
  serving_description: string;
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  components?: MealComponent[];
  verified: boolean;
  notes?: string | null;
}

export interface SetEntry {
  reps: number;
  weight_lb: number;
  notes?: string | null;
}

export interface ExerciseEntry {
  name: string;
  sets: SetEntry[];
  notes?: string | null;
}

export interface WorkoutSession {
  id: string;
  date: string;
  title: string;
  location: string;
  exercises: ExerciseEntry[];
  duration_min?: number | null;
  calories_burned?: number | null;
  notes?: string | null;
  created_at: string;
}

// --- Structured Generative UI Cards ---

export interface MealOptionItem {
  name: string;
  serving_description: string;
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  source: 'staple' | 'usda' | 'manual';
  staple_id?: string | null;
  verified: boolean;
}

export interface MealLoggedCard {
  type: 'meal_logged';
  meal: MealEntry;
  summary: DailySummary;
  can_undo: boolean;
}

export interface MealOptionsCard {
  type: 'meal_options';
  title: string;
  query: string;
  options: MealOptionItem[];
}

export interface PhotoItemBreakdown {
  name: string;
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  source: 'staple' | 'usda' | 'manual';
}

export interface PhotoConfirmCard {
  type: 'photo_confirm';
  name: string;
  items: PhotoItemBreakdown[];
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  scale_options: number[];
  notes?: string | null;
}

export interface WorkoutLoggedCard {
  type: 'workout_logged';
  workout: WorkoutSession;
  can_undo: boolean;
}

export interface MacroSnapshotCard {
  type: 'macro_snapshot';
  summary: DailySummary;
}

export type UICard =
  | MealLoggedCard
  | MealOptionsCard
  | PhotoConfirmCard
  | WorkoutLoggedCard
  | MacroSnapshotCard;

export interface TodayResponse {
  log: DailyLog;
  summary: DailySummary;
  staples: StapleItem[];
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  cards: UICard[];
  log: DailyLog;
  summary: DailySummary;
  staples?: StapleItem[];
}
