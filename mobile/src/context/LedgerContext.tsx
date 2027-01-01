import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from 'react';

import { api } from '../api';
import type {
  DailyLog,
  DailySummary,
  Phase,
  StapleItem,
  WorkoutSession,
} from '../types';

interface LedgerContextValue {
  log: DailyLog | null;
  summary: DailySummary | null;
  staples: StapleItem[];
  workouts: WorkoutSession[];
  loading: boolean;
  error: string | null;
  toast: { message: string; canUndoMeal?: boolean } | null;
  refresh: () => Promise<void>;
  applyLedgerUpdate: (log: DailyLog, summary: DailySummary) => void;
  logStaple: (staple: StapleItem) => Promise<void>;
  confirmMealOption: (payload: {
    name: string;
    calories: number;
    protein_g: number;
    carbs_g: number;
    fat_g: number;
    scale?: number;
    source?: 'staple' | 'usda' | 'manual';
    staple_id?: string | null;
    notes?: string | null;
  }) => Promise<void>;
  undoLastMeal: () => Promise<void>;
  deleteMeal: (mealId: string) => Promise<void>;
  logWeight: (weightLb: number) => Promise<void>;
  cyclePhase: () => Promise<void>;
  dismissToast: () => void;
}

const LedgerContext = createContext<LedgerContextValue | null>(null);

const PHASE_ORDER: Phase[] = ['cut', 'maintenance', 'bulk'];

export function LedgerProvider({ children }: { children: React.ReactNode }) {
  const [log, setLog] = useState<DailyLog | null>(null);
  const [summary, setSummary] = useState<DailySummary | null>(null);
  const [staples, setStaples] = useState<StapleItem[]>([]);
  const [workouts, setWorkouts] = useState<WorkoutSession[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<{
    message: string;
    canUndoMeal?: boolean;
  } | null>(null);

  const showToast = useCallback((message: string, canUndoMeal = false) => {
    setToast({ message, canUndoMeal });
  }, []);

  const dismissToast = useCallback(() => setToast(null), []);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [todayRes, workoutRes] = await Promise.all([
        api.getToday(),
        api.listWorkouts(),
      ]);
      setLog(todayRes.log);
      setSummary(todayRes.summary);
      setStaples(todayRes.staples);
      setWorkouts(workoutRes.workouts);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach backend.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const applyLedgerUpdate = useCallback(
    (nextLog: DailyLog, nextSummary: DailySummary) => {
      setLog(nextLog);
      setSummary(nextSummary);
    },
    []
  );

  const logStaple = useCallback(
    async (staple: StapleItem) => {
      const res = await api.logStaple(staple.id, 1.0);
      setLog(res.log);
      setSummary(res.summary);
      showToast(
        `Logged ${staple.name} (${staple.calories} kcal · ${staple.protein_g}g P)`,
        true
      );
    },
    [showToast]
  );

  const confirmMealOption = useCallback(
    async (payload: {
      name: string;
      calories: number;
      protein_g: number;
      carbs_g: number;
      fat_g: number;
      scale?: number;
      source?: 'staple' | 'usda' | 'manual';
      staple_id?: string | null;
      notes?: string | null;
    }) => {
      const res = await api.confirmMeal(payload);
      setLog(res.log);
      setSummary(res.summary);
      showToast(
        `Logged ${res.meal.name} (${res.meal.calories} kcal · ${res.meal.protein_g}g P)`,
        true
      );
    },
    [showToast]
  );

  const undoLastMeal = useCallback(async () => {
    const res = await api.undoLastMeal();
    setLog(res.log);
    setSummary(res.summary);
    showToast(`Removed ${res.removed.name}`, false);
  }, [showToast]);

  const deleteMeal = useCallback(
    async (mealId: string) => {
      const res = await api.deleteMeal(mealId);
      setLog(res.log);
      setSummary(res.summary);
      showToast(`Removed ${res.removed.name}`, false);
    },
    [showToast]
  );

  const logWeight = useCallback(
    async (weightLb: number) => {
      const res = await api.logWeight(weightLb);
      setLog(res.log);
      setSummary(res.summary);
      showToast(`Weight updated to ${weightLb.toFixed(1)} lb`, false);
    },
    [showToast]
  );

  const cyclePhase = useCallback(async () => {
    const current = summary?.phase || 'cut';
    const next = PHASE_ORDER[(PHASE_ORDER.indexOf(current) + 1) % PHASE_ORDER.length];
    const res = await api.updateActivity({ phase: next });
    setLog(res.log);
    setSummary(res.summary);
  }, [summary]);

  return (
    <LedgerContext.Provider
      value={{
        log,
        summary,
        staples,
        workouts,
        loading,
        error,
        toast,
        refresh,
        applyLedgerUpdate,
        logStaple,
        confirmMealOption,
        undoLastMeal,
        deleteMeal,
        logWeight,
        cyclePhase,
        dismissToast,
      }}
    >
      {children}
    </LedgerContext.Provider>
  );
}

export function useLedger(): LedgerContextValue {
  const ctx = useContext(LedgerContext);
  if (!ctx) {
    throw new Error('useLedger must be used inside LedgerProvider');
  }
  return ctx;
}
