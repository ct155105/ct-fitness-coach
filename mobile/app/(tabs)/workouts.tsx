import React, { useEffect, useRef, useState } from 'react';
import {
  Alert,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import { api } from '@/src/api';
import { useLedger } from '@/src/context/LedgerContext';
import { useAppTheme } from '@/src/theme';
import type { WorkoutSession } from '@/src/types';

interface DraftSet {
  reps: string;
  weight_lb: string;
  done: boolean;
}

interface DraftExercise {
  name: string;
  sets: DraftSet[];
}

export default function WorkoutsScreen() {
  const theme = useAppTheme();
  const scrollRef = useRef<React.ComponentRef<typeof ScrollView>>(null);
  const { workouts, loading, refresh, deleteWorkout, updateWorkout } = useLedger();

  const [editingWorkoutId, setEditingWorkoutId] = useState<string | null>(null);
  const [title, setTitle] = useState('');
  const [newExerciseName, setNewExerciseName] = useState('');
  const [saving, setSaving] = useState(false);
  const [restSeconds, setRestSeconds] = useState(90);
  const [timerRunning, setTimerRunning] = useState(false);
  const [exercises, setExercises] = useState<DraftExercise[]>([]);

  useEffect(() => {
    if (!timerRunning) return;
    const id = setInterval(() => {
      setRestSeconds((prev) => {
        if (prev <= 1) {
          setTimerRunning(false);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [timerRunning]);

  const formatTimer = (sec: number) => {
    const m = Math.floor(sec / 60);
    const r = sec % 60;
    return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
  };

  const toggleSet = (exIdx: number, setIdx: number) => {
    setExercises((prev) =>
      prev.map((ex, i) =>
        i !== exIdx
          ? ex
          : {
              ...ex,
              sets: ex.sets.map((s, j) => {
                if (j !== setIdx) return s;
                const nextDone = !s.done;
                if (nextDone) {
                  setRestSeconds(90);
                  setTimerRunning(true);
                }
                return { ...s, done: nextDone };
              }),
            }
      )
    );
  };

  const updateSetField = (
    exIdx: number,
    setIdx: number,
    field: 'reps' | 'weight_lb',
    val: string
  ) => {
    setExercises((prev) =>
      prev.map((ex, i) =>
        i !== exIdx
          ? ex
          : {
              ...ex,
              sets: ex.sets.map((s, j) =>
                j !== setIdx ? s : { ...s, [field]: val }
              ),
            }
      )
    );
  };

  const addSet = (exIdx: number) => {
    setExercises((prev) =>
      prev.map((ex, i) => {
        if (i !== exIdx) return ex;
        const last = ex.sets[ex.sets.length - 1] || {
          reps: '10',
          weight_lb: '50',
          done: false,
        };
        return {
          ...ex,
          sets: [...ex.sets, { reps: last.reps, weight_lb: last.weight_lb, done: false }],
        };
      })
    );
  };

  const addExercise = () => {
    const trimmed = newExerciseName.trim();
    if (!trimmed) return;
    setExercises((prev) => [
      ...prev,
      { name: trimmed, sets: [{ reps: '10', weight_lb: '45', done: false }] },
    ]);
    setNewExerciseName('');
  };

  const removeSet = (exIdx: number, setIdx: number) => {
    setExercises((prev) =>
      prev
        .map((ex, i) =>
          i !== exIdx
            ? ex
            : { ...ex, sets: ex.sets.filter((_, j) => j !== setIdx) }
        )
        .filter((ex) => ex.sets.length > 0)
    );
  };

  const removeExercise = (exIdx: number) => {
    setExercises((prev) => prev.filter((_, i) => i !== exIdx));
  };

  const resetBuilder = () => {
    setEditingWorkoutId(null);
    setTitle('');
    setExercises([]);
    setNewExerciseName('');
  };

  const loadWorkoutIntoBuilder = (w: WorkoutSession, mode: 'edit' | 'repeat') => {
    setEditingWorkoutId(mode === 'edit' ? w.id : null);
    setTitle(w.title);
    setExercises(
      w.exercises.map((ex) => ({
        name: ex.name,
        sets: ex.sets.map((s) => ({
          reps: String(s.reps),
          weight_lb: String(s.weight_lb),
          done: mode === 'edit',
        })),
      }))
    );
    setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 100);
  };

  const confirmDelete = (w: WorkoutSession) => {
    Alert.alert('Delete Workout', `Remove "${w.title}" (${w.date})?`, [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Delete',
        style: 'destructive',
        onPress: () => {
          if (editingWorkoutId === w.id) resetBuilder();
          void deleteWorkout(w);
        },
      },
    ]);
  };

  const saveSession = async () => {
    setSaving(true);
    try {
      const payload = exercises
        .map((ex) => ({
          name: ex.name,
          sets: ex.sets
            .map((s) => ({
              reps: Math.max(1, parseInt(s.reps, 10) || 0),
              weight_lb: Math.max(0, parseFloat(s.weight_lb) || 0),
            }))
            .filter((s) => s.reps > 0),
        }))
        .filter((ex) => ex.sets.length > 0);

      if (payload.length === 0) {
        Alert.alert('Add at least one exercise & set before saving.');
        return;
      }

      const finalTitle = title.trim() || 'Life Time Strength';
      if (editingWorkoutId) {
        await updateWorkout(editingWorkoutId, {
          title: finalTitle,
          location: 'Life Time',
          exercises: payload,
        });
        resetBuilder();
        Alert.alert('Workout Updated', `Updated "${finalTitle}".`);
      } else {
        await api.logWorkout({
          title: finalTitle,
          location: 'Life Time',
          exercises: payload,
        });
        await refresh();
        resetBuilder();
        Alert.alert('Workout Saved', `Logged "${finalTitle}" to Firestore.`);
      }
    } catch (err) {
      Alert.alert('Save failed', err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScrollView
      ref={scrollRef}
      style={[styles.root, { backgroundColor: theme.bg }]}
      contentContainerStyle={styles.scroll}
      refreshControl={
        <RefreshControl refreshing={loading} onRefresh={() => void refresh()} />
      }
    >
      {/* Logged Workouts (Compact Set × Rep × Weight View + Edit / Repeat / Delete) */}
      {workouts.length > 0 && (
        <View style={styles.section}>
          <View style={styles.rowBetween}>
            <Text style={[styles.sectionTitle, { color: theme.text }]}>
              Recent Sessions ({workouts.length})
            </Text>
            <Text style={[styles.mutedText, { color: theme.muted }]}>
              Pull down to refresh
            </Text>
          </View>
          {workouts.slice(0, 10).map((w) => (
            <View
              key={w.id}
              style={[
                styles.card,
                {
                  backgroundColor: theme.surface,
                  borderColor:
                    editingWorkoutId === w.id ? theme.blue : theme.border,
                  gap: 6,
                },
              ]}
            >
              <View style={styles.rowBetween}>
                <View style={{ flex: 1 }}>
                  <Text style={[styles.exName, { color: theme.text }]}>
                    {w.title}
                  </Text>
                  <Text style={[styles.mutedText, { color: theme.blue }]}>
                    {w.date} · {w.location}
                  </Text>
                </View>
                <Pressable
                  onPress={() => confirmDelete(w)}
                  style={[styles.smallIconBtn, { backgroundColor: theme.surfaceAlt }]}
                >
                  <Text style={{ color: theme.danger, fontSize: 12, fontWeight: '700' }}>
                    ✕
                  </Text>
                </Pressable>
              </View>
              {w.exercises.map((ex, idx) => (
                <Text
                  key={`${w.id}_ex_${idx}`}
                  style={[styles.mutedText, { color: theme.muted }]}
                >
                  • {ex.name}:{' '}
                  {ex.sets.map((s) => `${s.weight_lb} lb × ${s.reps}`).join(', ')}
                </Text>
              ))}
              {!!w.notes && (
                <Text style={[styles.mutedText, { color: theme.muted }]}>
                  Note: {w.notes}
                </Text>
              )}
              <View style={[styles.rowGap, { marginTop: 4 }]}>
                <Pressable
                  onPress={() => loadWorkoutIntoBuilder(w, 'edit')}
                  style={[styles.chipBtn, { backgroundColor: theme.surfaceAlt }]}
                >
                  <Text style={{ color: theme.text, fontSize: 12, fontWeight: '600' }}>
                    Edit
                  </Text>
                </Pressable>
                <Pressable
                  onPress={() => loadWorkoutIntoBuilder(w, 'repeat')}
                  style={[styles.chipBtn, { backgroundColor: theme.surfaceAlt }]}
                >
                  <Text style={{ color: theme.blue, fontSize: 12, fontWeight: '600' }}>
                    ↻ Repeat
                  </Text>
                </Pressable>
              </View>
            </View>
          ))}
        </View>
      )}

      {/* Header + Session Title */}
      <View style={styles.section}>
        <View style={styles.rowBetween}>
          <Text style={[styles.mutedText, { color: theme.muted }]}>
            {editingWorkoutId
              ? 'Editing Logged Session'
              : 'New Life Time Session · Structured Logger'}
          </Text>
          {editingWorkoutId && (
            <Pressable onPress={resetBuilder}>
              <Text style={{ color: theme.danger, fontSize: 12, fontWeight: '700' }}>
                Cancel Edit
              </Text>
            </Pressable>
          )}
        </View>
        <TextInput
          value={title}
          onChangeText={setTitle}
          placeholder="Workout title (e.g. Arms or Upper Body Push)"
          placeholderTextColor={theme.muted}
          style={[
            styles.titleInput,
            {
              color: theme.text,
              backgroundColor: theme.surface,
              borderColor: theme.border,
            },
          ]}
        />
      </View>

      {/* Rest Timer */}
      <View
        style={[
          styles.card,
          styles.rowBetween,
          { backgroundColor: theme.surface, borderColor: theme.border },
        ]}
      >
        <View>
          <Text style={[styles.mutedText, { color: theme.muted }]}>
            Rest Timer
          </Text>
          <Text style={[styles.timerText, { color: theme.text }]}>
            {formatTimer(restSeconds)}
          </Text>
        </View>
        <View style={styles.rowGap}>
          <Pressable
            onPress={() => setRestSeconds((s) => s + 30)}
            style={[styles.chipBtn, { backgroundColor: theme.surfaceAlt }]}
          >
            <Text style={{ color: theme.text, fontSize: 12, fontWeight: '700' }}>
              +30s
            </Text>
          </Pressable>
          <Pressable
            onPress={() => {
              if (!timerRunning && restSeconds === 0) setRestSeconds(90);
              setTimerRunning((r) => !r);
            }}
            style={[styles.chipBtn, { backgroundColor: theme.accent }]}
          >
            <Text style={{ color: '#052e16', fontSize: 12, fontWeight: '800' }}>
              {timerRunning ? 'Pause' : 'Start'}
            </Text>
          </Pressable>
        </View>
      </View>

      {/* Exercise Cards */}
      {exercises.map((ex, ei) => (
        <View
          key={`${ex.name}_${ei}`}
          style={[
            styles.card,
            { backgroundColor: theme.surface, borderColor: theme.border },
          ]}
        >
          <View style={styles.rowBetween}>
            <Text style={[styles.exName, { color: theme.text }]}>{ex.name}</Text>
            <Pressable onPress={() => removeExercise(ei)}>
              <Text style={{ color: theme.muted, fontSize: 12 }}>Remove</Text>
            </Pressable>
          </View>

          {ex.sets.map((s, si) => (
            <View
              key={si}
              style={[
                styles.setRow,
                {
                  backgroundColor: s.done ? theme.accentSoft : theme.surfaceAlt,
                },
              ]}
            >
              <Text style={[styles.setIdx, { color: theme.muted }]}>
                Set {si + 1}
              </Text>
              <TextInput
                keyboardType="numeric"
                value={s.weight_lb}
                onChangeText={(v) => updateSetField(ei, si, 'weight_lb', v)}
                style={[
                  styles.numInput,
                  {
                    color: theme.text,
                    backgroundColor: theme.surface,
                    borderColor: theme.border,
                  },
                ]}
              />
              <Text style={[styles.mutedText, { color: theme.muted }]}>lb ×</Text>
              <TextInput
                keyboardType="numeric"
                value={s.reps}
                onChangeText={(v) => updateSetField(ei, si, 'reps', v)}
                style={[
                  styles.numInput,
                  {
                    color: theme.text,
                    backgroundColor: theme.surface,
                    borderColor: theme.border,
                  },
                ]}
              />
              <Pressable
                onPress={() => toggleSet(ei, si)}
                style={[
                  styles.doneBtn,
                  {
                    backgroundColor: s.done ? theme.accent : theme.surface,
                    borderColor: theme.border,
                  },
                ]}
              >
                <Text
                  style={{
                    color: s.done ? '#052e16' : theme.text,
                    fontSize: 12,
                    fontWeight: '700',
                  }}
                >
                  {s.done ? '✓' : 'Log'}
                </Text>
              </Pressable>
              <Pressable
                onPress={() => removeSet(ei, si)}
                style={{ paddingHorizontal: 4 }}
              >
                <Text style={{ color: theme.muted, fontSize: 12 }}>✕</Text>
              </Pressable>
            </View>
          ))}

          <Pressable onPress={() => addSet(ei)}>
            <Text style={{ color: theme.blue, fontSize: 13, fontWeight: '600' }}>
              + Add Set
            </Text>
          </Pressable>
        </View>
      ))}

      {/* Add Exercise */}
      <View style={styles.rowGap}>
        <TextInput
          value={newExerciseName}
          onChangeText={setNewExerciseName}
          placeholder="Add exercise (e.g. Cable Row)"
          placeholderTextColor={theme.muted}
          style={[
            styles.flexInput,
            {
              color: theme.text,
              backgroundColor: theme.surface,
              borderColor: theme.border,
            },
          ]}
        />
        <Pressable
          onPress={addExercise}
          style={[styles.addBtn, { backgroundColor: theme.blue }]}
        >
          <Text style={{ color: '#ffffff', fontWeight: '700', fontSize: 13 }}>
            Add
          </Text>
        </Pressable>
      </View>

      {/* Save / Update Session */}
      <Pressable
        disabled={saving || exercises.length === 0}
        onPress={() => void saveSession()}
        style={[
          styles.saveBtn,
          {
            backgroundColor: theme.accent,
            opacity: saving || exercises.length === 0 ? 0.5 : 1,
          },
        ]}
      >
        <Text style={{ color: '#052e16', fontSize: 15, fontWeight: '800' }}>
          {saving
            ? 'Saving...'
            : editingWorkoutId
              ? 'Update Workout Session'
              : 'Save Life Time Session'}
        </Text>
      </Pressable>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  scroll: { padding: 16, gap: 14, paddingBottom: 40 },
  section: { gap: 8 },
  sectionTitle: { fontSize: 15, fontWeight: '700' },
  mutedText: { fontSize: 12, fontVariant: ['tabular-nums'] },
  titleInput: {
    borderWidth: 1,
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 16,
    fontWeight: '700',
  },
  card: { borderWidth: 1, borderRadius: 16, padding: 14, gap: 10 },
  rowBetween: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  rowGap: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  timerText: { fontSize: 24, fontWeight: '800', fontVariant: ['tabular-nums'] },
  chipBtn: { paddingHorizontal: 12, paddingVertical: 8, borderRadius: 10 },
  smallIconBtn: {
    width: 28,
    height: 28,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  exName: { fontSize: 15, fontWeight: '700' },
  setRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    padding: 8,
    borderRadius: 10,
  },
  setIdx: { width: 42, fontSize: 12, fontWeight: '600' },
  numInput: {
    width: 58,
    borderWidth: 1,
    borderRadius: 8,
    paddingVertical: 4,
    paddingHorizontal: 8,
    textAlign: 'center',
    fontSize: 13,
    fontWeight: '700',
  },
  doneBtn: {
    marginLeft: 'auto',
    borderWidth: 1,
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 6,
  },
  flexInput: {
    flex: 1,
    borderWidth: 1,
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
  },
  addBtn: { paddingHorizontal: 16, paddingVertical: 11, borderRadius: 12 },
  saveBtn: {
    paddingVertical: 14,
    borderRadius: 14,
    alignItems: 'center',
  },
});
