import type {
  ChatResponse,
  DailyLog,
  DailySummary,
  ExerciseEntry,
  MealEntry,
  Phase,
  TodayResponse,
  WorkoutSession,
} from './types';

const BASE_URL = (
  process.env.EXPO_PUBLIC_API_URL || 'http://127.0.0.1:8000'
).replace(/\/+$/, '');

const AUTH_TOKEN = process.env.EXPO_PUBLIC_API_TOKEN || '';

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(init.headers as Record<string, string> | undefined),
  };
  if (AUTH_TOKEN) {
    headers.Authorization = `Bearer ${AUTH_TOKEN}`;
  }

  const res = await fetch(`${BASE_URL}${path}`, { ...init, headers });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text || res.statusText}`);
  }
  return (await res.json()) as T;
}

export const api = {
  baseUrl: BASE_URL,

  getToday(date?: string): Promise<TodayResponse> {
    const q = date ? `?date=${encodeURIComponent(date)}` : '';
    return request<TodayResponse>(`/api/today${q}`);
  },

  logStaple(
    stapleId: string,
    multiplier = 1.0
  ): Promise<{ meal: MealEntry; log: DailyLog; summary: DailySummary }> {
    return request(`/api/staples/${encodeURIComponent(stapleId)}/log`, {
      method: 'POST',
      body: JSON.stringify({ multiplier }),
    });
  },

  confirmMeal(payload: {
    name: string;
    calories: number;
    protein_g: number;
    carbs_g: number;
    fat_g: number;
    scale?: number;
    source?: 'staple' | 'usda' | 'manual';
    staple_id?: string | null;
    notes?: string | null;
  }): Promise<{ meal: MealEntry; log: DailyLog; summary: DailySummary }> {
    return request('/api/meals/confirm', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  undoLastMeal(): Promise<{
    removed: MealEntry;
    log: DailyLog;
    summary: DailySummary;
  }> {
    return request('/api/meals/undo-last', { method: 'POST' });
  },

  deleteMeal(
    mealId: string
  ): Promise<{ removed: MealEntry; log: DailyLog; summary: DailySummary }> {
    return request(`/api/meals/${encodeURIComponent(mealId)}`, {
      method: 'DELETE',
    });
  },

  logWeight(
    weightLb: number,
    note?: string
  ): Promise<{ log: DailyLog; summary: DailySummary }> {
    return request('/api/weight', {
      method: 'POST',
      body: JSON.stringify({ weight_lb: weightLb, note }),
    });
  },

  updateActivity(payload: {
    steps?: number;
    calories_burned?: number;
    active_calories?: number;
    phase?: Phase;
  }): Promise<{ log: DailyLog; summary: DailySummary }> {
    return request('/api/activity', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  listWorkouts(): Promise<{ workouts: WorkoutSession[] }> {
    return request('/api/workouts');
  },

  logWorkout(payload: {
    title: string;
    exercises: ExerciseEntry[];
    location?: string;
    duration_min?: number;
    notes?: string;
  }): Promise<{ workout: WorkoutSession }> {
    return request('/api/workouts', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  undoLastWorkout(): Promise<{ removed: WorkoutSession }> {
    return request('/api/workouts/undo-last', { method: 'POST' });
  },

  sendChat(payload: {
    message: string;
    image_base64?: string;
    image_mime_type?: string;
    session_id?: string | null;
  }): Promise<ChatResponse> {
    return request('/api/chat', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
};
