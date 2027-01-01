import React, { useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Modal,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useRouter } from 'expo-router';

import { useLedger } from '@/src/context/LedgerContext';
import { useAppTheme } from '@/src/theme';
import type { MealComponent, StapleItem, WorkoutSession } from '@/src/types';

export default function TodayScreen() {
  const theme = useAppTheme();
  const router = useRouter();
  const {
    log,
    summary,
    staples,
    workouts,
    loading,
    error,
    toast,
    refresh,
    logStaple,
    deleteStaple,
    deleteWorkout,
    undoLastMeal,
    deleteMeal,
    logWeight,
    cyclePhase,
    dismissToast,
  } = useLedger();

  const [expandedMeals, setExpandedMeals] = useState<Record<string, boolean>>({});
  const [manageVisible, setManageVisible] = useState(false);
  const [customizingStaple, setCustomizingStaple] = useState<StapleItem | null>(null);
  const [customQtys, setCustomQtys] = useState<number[]>([]);

  const toggleMealExpand = (mealId: string) => {
    setExpandedMeals((prev) => ({ ...prev, [mealId]: !prev[mealId] }));
  };

  const openCustomizeStaple = (staple: StapleItem) => {
    const comps = staple.components || [];
    setCustomQtys(comps.map((c) => c.quantity));
    setCustomizingStaple(staple);
  };

  const confirmDeleteWorkout = (w: WorkoutSession) => {
    Alert.alert(
      'Delete Workout',
      `Remove "${w.title}" (${w.date})?`,
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Delete',
          style: 'destructive',
          onPress: () => void deleteWorkout(w),
        },
      ]
    );
  };

  const confirmDeleteStaple = (staple: StapleItem) => {
    Alert.alert(
      'Delete Staple',
      `Remove "${staple.name}" from your saved staples?`,
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Delete',
          style: 'destructive',
          onPress: () => void deleteStaple(staple),
        },
      ]
    );
  };

  const buildCustomComponents = (): MealComponent[] => {
    if (!customizingStaple?.components) return [];
    const built: MealComponent[] = [];
    customizingStaple.components.forEach((comp, idx) => {
      const nextQty = customQtys[idx] ?? comp.quantity;
      if (nextQty <= 0) return;
      const ratio = comp.quantity > 0 ? nextQty / comp.quantity : 0;
      built.push({
        ...comp,
        quantity: Math.round(nextQty * 100) / 100,
        calories: Math.round(comp.calories * ratio * 10) / 10,
        protein_g: Math.round(comp.protein_g * ratio * 10) / 10,
        carbs_g: Math.round(comp.carbs_g * ratio * 10) / 10,
        fat_g: Math.round(comp.fat_g * ratio * 10) / 10,
      });
    });
    return built;
  };

  const customPreview = buildCustomComponents();
  const customTotals = {
    calories: Math.round(customPreview.reduce((s, c) => s + c.calories, 0)),
    protein_g: Math.round(customPreview.reduce((s, c) => s + c.protein_g, 0) * 10) / 10,
    carbs_g: Math.round(customPreview.reduce((s, c) => s + c.carbs_g, 0) * 10) / 10,
    fat_g: Math.round(customPreview.reduce((s, c) => s + c.fat_g, 0) * 10) / 10,
  };

  const todayWorkouts = summary
    ? workouts.filter((w) => w.date === summary.date)
    : [];

  const phaseLabel = summary
    ? `${summary.phase.toUpperCase()} · ${summary.target_calorie_delta >= 0 ? '+' : ''}${summary.target_calorie_delta}`
    : 'CUT · -500';

  const calPct = summary
    ? Math.min(
        100,
        Math.round(
          (summary.consumed.calories /
            Math.max(1, summary.effective_calorie_target)) *
            100
        )
      )
    : 0;

  const protPct = summary
    ? Math.min(
        100,
        Math.round(
          (summary.consumed.protein_g / Math.max(1, summary.protein_target_min)) *
            100
        )
      )
    : 0;

  const currentWeight = summary?.weight_lb ?? 198.0;

  return (
    <View style={[styles.root, { backgroundColor: theme.bg }]}>
      <ScrollView
        contentContainerStyle={styles.scroll}
        refreshControl={
          <RefreshControl refreshing={loading} onRefresh={() => void refresh()} />
        }
      >
        {/* Top Row: Date + Phase Switch */}
        <View style={styles.rowBetween}>
          <View>
            <Text style={[styles.mutedText, { color: theme.muted }]}>
              {summary?.date || 'Today'}
            </Text>
            <Text style={[styles.heading, { color: theme.text }]}>
              Today&apos;s Ledger
            </Text>
          </View>
          <Pressable
            onPress={() => void cyclePhase()}
            style={[styles.phaseBadge, { backgroundColor: theme.accentSoft }]}
          >
            <Text style={[styles.phaseText, { color: theme.accentInk }]}>
              {phaseLabel} ↻
            </Text>
          </Pressable>
        </View>

        {error && (
          <View
            style={[
              styles.card,
              { backgroundColor: theme.surface, borderColor: theme.danger },
            ]}
          >
            <Text style={{ color: theme.danger, fontSize: 13, fontWeight: '600' }}>
              Backend unreachable: {error}
            </Text>
            <Text style={[styles.mutedText, { color: theme.muted, marginTop: 4 }]}>
              Pull down to retry or verify EXPO_PUBLIC_API_URL.
            </Text>
          </View>
        )}

        {loading && !summary ? (
          <ActivityIndicator size="large" color={theme.accent} style={{ marginTop: 40 }} />
        ) : (
          summary && (
            <>
              {/* Macro Budget Card */}
              <View
                style={[
                  styles.card,
                  { backgroundColor: theme.surface, borderColor: theme.border },
                ]}
              >
                <View style={styles.rowBetween}>
                  <View>
                    <Text style={[styles.mutedText, { color: theme.muted }]}>
                      Remaining Calories
                    </Text>
                    <Text style={[styles.heroNumber, { color: theme.text }]}>
                      {Math.round(summary.remaining_calories)}{' '}
                      <Text style={[styles.heroUnit, { color: theme.muted }]}>
                        kcal
                      </Text>
                    </Text>
                  </View>
                  <View style={{ alignItems: 'flex-end' }}>
                    <Text style={[styles.mutedText, { color: theme.muted }]}>
                      Eaten / Target
                    </Text>
                    <Text style={[styles.statBold, { color: theme.text }]}>
                      {Math.round(summary.consumed.calories)} /{' '}
                      {Math.round(summary.effective_calorie_target)}
                    </Text>
                  </View>
                </View>

                <View
                  style={[styles.barTrack, { backgroundColor: theme.ringTrack }]}
                >
                  <View
                    style={[
                      styles.barFill,
                      { width: `${calPct}%`, backgroundColor: theme.accent },
                    ]}
                  />
                </View>

                {/* Protein Progress */}
                <View style={styles.rowBetween}>
                  <Text style={[styles.labelBold, { color: theme.blue }]}>
                    Protein
                  </Text>
                  <Text style={[styles.statBold, { color: theme.text }]}>
                    {summary.consumed.protein_g}g / {summary.protein_target_min}–
                    {summary.protein_target_max}g
                  </Text>
                </View>
                <View
                  style={[styles.barTrack, { backgroundColor: theme.ringTrack }]}
                >
                  <View
                    style={[
                      styles.barFill,
                      { width: `${protPct}%`, backgroundColor: theme.blue },
                    ]}
                  />
                </View>

                <View
                  style={[
                    styles.footerRow,
                    { borderTopColor: theme.border },
                  ]}
                >
                  <View
                    style={[
                      styles.anchorPill,
                      {
                        backgroundColor: summary.early_anchor_hit
                          ? theme.accentSoft
                          : theme.surfaceAlt,
                      },
                    ]}
                  >
                    <Text
                      style={{
                        color: summary.early_anchor_hit
                          ? theme.accentInk
                          : theme.muted,
                        fontSize: 12,
                        fontWeight: '600',
                      }}
                    >
                      Early Anchor: {summary.early_protein_g}g{' '}
                      {summary.early_anchor_hit ? '✓' : '/ 40g'}
                    </Text>
                  </View>
                  <Text style={[styles.mutedText, { color: theme.muted }]}>
                    C {summary.consumed.carbs_g}g · F {summary.consumed.fat_g}g
                  </Text>
                </View>
              </View>

              {/* 1-Tap Staples */}
              <View style={styles.section}>
                <View style={styles.rowBetween}>
                  <Text style={[styles.sectionTitle, { color: theme.text }]}>
                    1-Tap Staples ({staples.length})
                  </Text>
                  <Pressable onPress={() => setManageVisible(true)}>
                    <Text style={{ color: theme.blue, fontSize: 13, fontWeight: '600' }}>
                      Manage
                    </Text>
                  </Pressable>
                </View>
                {staples.length > 0 ? (
                  <ScrollView
                    horizontal
                    showsHorizontalScrollIndicator={false}
                    contentContainerStyle={styles.stapleRow}
                  >
                    {staples.map((staple) => {
                      const isComposite =
                        Boolean(staple.components && staple.components.length > 0);
                      return (
                        <View
                          key={staple.id}
                          style={[
                            styles.stapleChip,
                            {
                              backgroundColor: theme.surface,
                              borderColor: theme.border,
                            },
                          ]}
                        >
                          <View style={styles.stapleChipTop}>
                            <Pressable
                              onPress={() => void logStaple(staple)}
                              style={{ flex: 1 }}
                            >
                              <Text style={[styles.stapleName, { color: theme.text }]}>
                                + {staple.name}
                              </Text>
                              <Text style={[styles.mutedText, { color: theme.muted }]}>
                                {staple.calories} kcal · {staple.protein_g}g P
                                {isComposite
                                  ? ` · ${staple.components?.length} items`
                                  : ''}
                              </Text>
                            </Pressable>
                            {isComposite && (
                              <Pressable
                                onPress={() => openCustomizeStaple(staple)}
                                style={[
                                  styles.customizeBtn,
                                  { backgroundColor: theme.surfaceAlt },
                                ]}
                              >
                                <Text style={{ color: theme.blue, fontSize: 12, fontWeight: '700' }}>
                                  ⚙
                                </Text>
                              </Pressable>
                            )}
                          </View>
                        </View>
                      );
                    })}
                  </ScrollView>
                ) : (
                  <View
                    style={[
                      styles.card,
                      { backgroundColor: theme.surface, borderColor: theme.border },
                    ]}
                  >
                    <Text style={[styles.mutedText, { color: theme.muted }]}>
                      No saved staples yet. Ask Coach to save any brand or recipe as a staple.
                    </Text>
                  </View>
                )}
              </View>

              {/* Biometrics & Activity */}
              <View style={styles.twoCol}>
                <View
                  style={[
                    styles.card,
                    styles.flex1,
                    { backgroundColor: theme.surface, borderColor: theme.border },
                  ]}
                >
                  <Text style={[styles.mutedText, { color: theme.muted }]}>
                    Morning Weight
                  </Text>
                  <View style={[styles.rowBetween, { marginTop: 4 }]}>
                    <Text style={[styles.statLarge, { color: theme.text }]}>
                      {summary.weight_lb ? `${summary.weight_lb.toFixed(1)} lb` : '—'}
                    </Text>
                    <View style={styles.stepperRow}>
                      <Pressable
                        onPress={() =>
                          void logWeight(Math.round((currentWeight - 0.2) * 10) / 10)
                        }
                        style={[
                          styles.stepperBtn,
                          { backgroundColor: theme.surfaceAlt },
                        ]}
                      >
                        <Text style={{ color: theme.text, fontWeight: '700' }}>−</Text>
                      </Pressable>
                      <Pressable
                        onPress={() =>
                          void logWeight(Math.round((currentWeight + 0.2) * 10) / 10)
                        }
                        style={[
                          styles.stepperBtn,
                          { backgroundColor: theme.surfaceAlt },
                        ]}
                      >
                        <Text style={{ color: theme.text, fontWeight: '700' }}>+</Text>
                      </Pressable>
                    </View>
                  </View>
                </View>

                <View
                  style={[
                    styles.card,
                    styles.flex1,
                    { backgroundColor: theme.surface, borderColor: theme.border },
                  ]}
                >
                  <Text style={[styles.mutedText, { color: theme.muted }]}>
                    Steps / Burn
                  </Text>
                  <Text
                    style={[styles.statLarge, { color: theme.text, marginTop: 4 }]}
                  >
                    {summary.steps ? summary.steps.toLocaleString() : '—'}
                  </Text>
                  <Text style={[styles.mutedText, { color: theme.muted }]}>
                    {summary.calories_burned
                      ? `${Math.round(summary.calories_burned)} kcal burned`
                      : 'Default 2,600 target'}
                  </Text>
                </View>
              </View>

              {/* Logged Meals */}
              <View style={styles.section}>
                <View style={styles.rowBetween}>
                  <Text style={[styles.sectionTitle, { color: theme.text }]}>
                    Logged Meals ({log?.meals.length || 0})
                  </Text>
                  <Pressable onPress={() => router.push('/(tabs)/coach')}>
                    <Text style={{ color: theme.blue, fontSize: 13, fontWeight: '600' }}>
                      + Photo / Chat
                    </Text>
                  </Pressable>
                </View>

                {log && log.meals.length > 0 ? (
                  <View style={styles.mealList}>
                    {log.meals.map((meal) => {
                      const hasComponents =
                        Boolean(meal.components && meal.components.length > 0);
                      const isExpanded = Boolean(expandedMeals[meal.id]);
                      return (
                        <View
                          key={meal.id}
                          style={[
                            styles.mealCardWrap,
                            {
                              backgroundColor: theme.surface,
                              borderColor: theme.border,
                            },
                          ]}
                        >
                          <View style={styles.mealCardRow}>
                            <Pressable
                              disabled={!hasComponents}
                              onPress={() => toggleMealExpand(meal.id)}
                              style={{ flex: 1 }}
                            >
                              <Text style={[styles.mealName, { color: theme.text }]}>
                                {meal.name}
                              </Text>
                              <Text style={[styles.mutedText, { color: theme.muted }]}>
                                {meal.source.toUpperCase()} · {meal.calories} kcal ·{' '}
                                {meal.protein_g}g P · {meal.carbs_g}g C · {meal.fat_g}g F
                              </Text>
                              {hasComponents && (
                                <Text
                                  style={{
                                    color: theme.blue,
                                    fontSize: 11,
                                    fontWeight: '600',
                                    marginTop: 4,
                                  }}
                                >
                                  {isExpanded
                                    ? '▴ Hide ingredients'
                                    : `▾ ${meal.components?.length} ingredients`}
                                </Text>
                              )}
                            </Pressable>
                            <Pressable
                              onPress={() => void deleteMeal(meal.id)}
                              style={[
                                styles.deleteBtn,
                                { backgroundColor: theme.surfaceAlt },
                              ]}
                            >
                              <Text style={{ color: theme.text, fontSize: 12 }}>✕</Text>
                            </Pressable>
                          </View>

                          {hasComponents && isExpanded && (
                            <View
                              style={[
                                styles.componentsList,
                                { borderTopColor: theme.border },
                              ]}
                            >
                              {meal.components?.map((comp, idx) => (
                                <View
                                  key={`${meal.id}_c_${idx}`}
                                  style={styles.componentRow}
                                >
                                  <Text
                                    style={[
                                      styles.componentName,
                                      { color: theme.text },
                                    ]}
                                  >
                                    • {comp.quantity} {comp.unit} {comp.name}
                                  </Text>
                                  <Text
                                    style={[
                                      styles.mutedText,
                                      { color: theme.muted },
                                    ]}
                                  >
                                    {comp.calories} kcal · {comp.protein_g}g P
                                  </Text>
                                </View>
                              ))}
                            </View>
                          )}
                        </View>
                      );
                    })}
                  </View>
                ) : (
                  <View
                    style={[
                      styles.card,
                      { backgroundColor: theme.surface, borderColor: theme.border },
                    ]}
                  >
                    <Text style={[styles.mutedText, { color: theme.muted }]}>
                      No meals logged yet today. Tap a staple above or snap a plate in Coach.
                    </Text>
                  </View>
                )}
              </View>

              {/* Today's Workouts */}
              <View style={styles.section}>
                <View style={styles.rowBetween}>
                  <Text style={[styles.sectionTitle, { color: theme.text }]}>
                    Today&apos;s Workouts ({todayWorkouts.length})
                  </Text>
                  <Pressable onPress={() => router.push('/(tabs)/workouts')}>
                    <Text style={{ color: theme.blue, fontSize: 13, fontWeight: '600' }}>
                      Open Workouts
                    </Text>
                  </Pressable>
                </View>

                {todayWorkouts.length > 0 ? (
                  <View style={styles.mealList}>
                    {todayWorkouts.map((w) => (
                      <View
                        key={w.id}
                        style={[
                          styles.card,
                          {
                            backgroundColor: theme.surface,
                            borderColor: theme.border,
                            gap: 6,
                          },
                        ]}
                      >
                        <View style={styles.rowBetween}>
                          <View style={{ flex: 1 }}>
                            <Text style={[styles.mealName, { color: theme.text }]}>
                              {w.title}
                            </Text>
                            <Text style={[styles.mutedText, { color: theme.blue }]}>
                              {w.location}
                            </Text>
                          </View>
                          <Pressable
                            onPress={() => confirmDeleteWorkout(w)}
                            style={[
                              styles.deleteBtn,
                              { backgroundColor: theme.surfaceAlt },
                            ]}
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
                            {ex.sets
                              .map((s) => `${s.weight_lb} lb × ${s.reps}`)
                              .join(', ')}
                          </Text>
                        ))}
                      </View>
                    ))}
                  </View>
                ) : (
                  <View
                    style={[
                      styles.card,
                      { backgroundColor: theme.surface, borderColor: theme.border },
                    ]}
                  >
                    <Text style={[styles.mutedText, { color: theme.muted }]}>
                      No workouts logged yet today. Dictate a session in Coach or log sets in Workouts.
                    </Text>
                  </View>
                )}
              </View>
            </>
          )
        )}
      </ScrollView>

      {/* Manage Staples Modal */}
      <Modal
        visible={manageVisible}
        animationType="slide"
        transparent
        onRequestClose={() => setManageVisible(false)}
      >
        <View style={styles.modalBackdrop}>
          <View
            style={[
              styles.modalSheet,
              { backgroundColor: theme.surface, borderColor: theme.border },
            ]}
          >
            <View style={styles.rowBetween}>
              <Text style={[styles.heading, { color: theme.text, fontSize: 18 }]}>
                Saved Staples ({staples.length})
              </Text>
              <Pressable onPress={() => setManageVisible(false)}>
                <Text style={{ color: theme.blue, fontSize: 14, fontWeight: '700' }}>
                  Done
                </Text>
              </Pressable>
            </View>
            <Text style={[styles.mutedText, { color: theme.muted }]}>
              Tap Delete to remove placeholders, or ask Coach to save new brands & recipes.
            </Text>

            <ScrollView style={{ maxHeight: 420 }} contentContainerStyle={{ gap: 10 }}>
              {staples.length === 0 ? (
                <Text style={[styles.mutedText, { color: theme.muted, paddingVertical: 16 }]}>
                  No staples saved.
                </Text>
              ) : (
                staples.map((s) => {
                  const hasComps = Boolean(s.components && s.components.length > 0);
                  return (
                    <View
                      key={s.id}
                      style={[
                        styles.card,
                        {
                          backgroundColor: theme.bg,
                          borderColor: theme.border,
                          gap: 6,
                        },
                      ]}
                    >
                      <View style={styles.rowBetween}>
                        <Text style={[styles.mealName, { color: theme.text, flex: 1 }]}>
                          {s.name}
                        </Text>
                        <Text
                          style={{
                            color: s.verified ? theme.accent : theme.muted,
                            fontSize: 11,
                            fontWeight: '700',
                          }}
                        >
                          {s.verified ? 'Verified' : 'Draft'}
                        </Text>
                      </View>
                      <Text style={[styles.mutedText, { color: theme.muted }]}>
                        {s.serving_description}
                      </Text>
                      <Text style={[styles.statBold, { color: theme.text, fontSize: 13 }]}>
                        {s.calories} kcal · {s.protein_g}g P · {s.carbs_g}g C · {s.fat_g}g F
                      </Text>
                      {hasComps && (
                        <View style={{ gap: 2, marginTop: 2 }}>
                          {s.components?.map((c, idx) => (
                            <Text
                              key={`${s.id}_mc_${idx}`}
                              style={[styles.mutedText, { color: theme.muted }]}
                            >
                              • {c.quantity} {c.unit} {c.name} ({c.calories} kcal, {c.protein_g}g P)
                            </Text>
                          ))}
                        </View>
                      )}
                      <View style={styles.modalActionsRow}>
                        {hasComps ? (
                          <Pressable
                            onPress={() => {
                              setManageVisible(false);
                              openCustomizeStaple(s);
                            }}
                            style={[
                              styles.modalBtn,
                              { backgroundColor: theme.surfaceAlt },
                            ]}
                          >
                            <Text style={{ color: theme.blue, fontSize: 12, fontWeight: '700' }}>
                              Customize & Log
                            </Text>
                          </Pressable>
                        ) : (
                          <Pressable
                            onPress={() => {
                              void logStaple(s);
                              setManageVisible(false);
                            }}
                            style={[
                              styles.modalBtn,
                              { backgroundColor: theme.surfaceAlt },
                            ]}
                          >
                            <Text style={{ color: theme.text, fontSize: 12, fontWeight: '700' }}>
                              + Log Now
                            </Text>
                          </Pressable>
                        )}
                        <Pressable
                          onPress={() => confirmDeleteStaple(s)}
                          style={[
                            styles.modalBtn,
                            { backgroundColor: theme.surfaceAlt },
                          ]}
                        >
                          <Text style={{ color: theme.danger, fontSize: 12, fontWeight: '700' }}>
                            Delete
                          </Text>
                        </Pressable>
                      </View>
                    </View>
                  );
                })
              )}
            </ScrollView>
          </View>
        </View>
      </Modal>

      {/* Customize Composite Staple Modal */}
      <Modal
        visible={customizingStaple !== null}
        animationType="slide"
        transparent
        onRequestClose={() => setCustomizingStaple(null)}
      >
        <View style={styles.modalBackdrop}>
          <View
            style={[
              styles.modalSheet,
              { backgroundColor: theme.surface, borderColor: theme.border },
            ]}
          >
            <View style={styles.rowBetween}>
              <Text style={[styles.heading, { color: theme.text, fontSize: 18 }]}>
                Customize {customizingStaple?.name}
              </Text>
              <Pressable onPress={() => setCustomizingStaple(null)}>
                <Text style={{ color: theme.muted, fontSize: 14, fontWeight: '700' }}>
                  Cancel
                </Text>
              </Pressable>
            </View>
            <Text style={[styles.statBold, { color: theme.accent }]}>
              Total: {customTotals.calories} kcal · {customTotals.protein_g}g P ·{' '}
              {customTotals.carbs_g}g C · {customTotals.fat_g}g F
            </Text>

            <ScrollView style={{ maxHeight: 340 }} contentContainerStyle={{ gap: 10 }}>
              {customizingStaple?.components?.map((comp, idx) => {
                const qty = customQtys[idx] ?? comp.quantity;
                const ratio = comp.quantity > 0 ? qty / comp.quantity : 0;
                return (
                  <View
                    key={`${comp.name}_${idx}`}
                    style={[
                      styles.card,
                      {
                        backgroundColor: theme.bg,
                        borderColor: theme.border,
                        flexDirection: 'row',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                      },
                    ]}
                  >
                    <View style={{ flex: 1 }}>
                      <Text style={[styles.mealName, { color: theme.text }]}>
                        {comp.name}
                      </Text>
                      <Text style={[styles.mutedText, { color: theme.muted }]}>
                        {qty} {comp.unit} · {Math.round(comp.calories * ratio)} kcal ·{' '}
                        {Math.round(comp.protein_g * ratio * 10) / 10}g P
                      </Text>
                    </View>
                    <View style={styles.stepperRow}>
                      <Pressable
                        onPress={() =>
                          setCustomQtys((prev) =>
                            prev.map((v, i) =>
                              i === idx ? Math.max(0, Math.round((v - 0.5) * 10) / 10) : v
                            )
                          )
                        }
                        style={[styles.stepperBtn, { backgroundColor: theme.surfaceAlt }]}
                      >
                        <Text style={{ color: theme.text, fontWeight: '700' }}>−</Text>
                      </Pressable>
                      <Pressable
                        onPress={() =>
                          setCustomQtys((prev) =>
                            prev.map((v, i) =>
                              i === idx ? Math.round((v + 0.5) * 10) / 10 : v
                            )
                          )
                        }
                        style={[styles.stepperBtn, { backgroundColor: theme.surfaceAlt }]}
                      >
                        <Text style={{ color: theme.text, fontWeight: '700' }}>+</Text>
                      </Pressable>
                    </View>
                  </View>
                );
              })}
            </ScrollView>

            <Pressable
              disabled={customPreview.length === 0}
              onPress={async () => {
                if (!customizingStaple || customPreview.length === 0) return;
                await logStaple(customizingStaple, customPreview);
                setCustomizingStaple(null);
              }}
              style={[
                styles.primaryModalBtn,
                {
                  backgroundColor: theme.accent,
                  opacity: customPreview.length === 0 ? 0.5 : 1,
                },
              ]}
            >
              <Text style={{ color: '#052e16', fontWeight: '800', fontSize: 14 }}>
                Log Customized Meal ({customTotals.calories} kcal · {customTotals.protein_g}g P)
              </Text>
            </Pressable>
          </View>
        </View>
      </Modal>

      {/* Instant Undo Toast */}
      {toast && (
        <View style={styles.toast}>
          <Text style={styles.toastText} numberOfLines={1}>
            {toast.message}
          </Text>
          <View style={styles.toastActions}>
            {toast.canUndoMeal && (
              <Pressable
                onPress={() => void undoLastMeal()}
                style={[styles.undoBtn, { backgroundColor: theme.accent }]}
              >
                <Text style={styles.undoBtnText}>Undo</Text>
              </Pressable>
            )}
            <Pressable onPress={dismissToast} style={{ paddingHorizontal: 6 }}>
              <Text style={{ color: '#9ca3af', fontSize: 14 }}>✕</Text>
            </Pressable>
          </View>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  scroll: { padding: 16, gap: 14, paddingBottom: 84 },
  rowBetween: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  heading: { fontSize: 22, fontWeight: '800', letterSpacing: -0.3 },
  mutedText: { fontSize: 12, fontVariant: ['tabular-nums'] },
  phaseBadge: { paddingHorizontal: 12, paddingVertical: 6, borderRadius: 999 },
  phaseText: { fontSize: 12, fontWeight: '700' },
  card: { borderWidth: 1, borderRadius: 18, padding: 14, gap: 10 },
  heroNumber: { fontSize: 30, fontWeight: '800', fontVariant: ['tabular-nums'] },
  heroUnit: { fontSize: 14, fontWeight: '500' },
  statBold: { fontSize: 14, fontWeight: '700', fontVariant: ['tabular-nums'] },
  statLarge: { fontSize: 17, fontWeight: '800', fontVariant: ['tabular-nums'] },
  labelBold: { fontSize: 13, fontWeight: '700' },
  barTrack: { height: 8, borderRadius: 999, overflow: 'hidden' },
  barFill: { height: '100%', borderRadius: 999 },
  footerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingTop: 10,
    borderTopWidth: 1,
  },
  anchorPill: { paddingHorizontal: 8, paddingVertical: 4, borderRadius: 8 },
  section: { gap: 8 },
  sectionTitle: { fontSize: 15, fontWeight: '700' },
  stapleRow: { gap: 10, paddingVertical: 2 },
  stapleChip: {
    borderWidth: 1,
    borderRadius: 14,
    paddingHorizontal: 12,
    paddingVertical: 10,
    gap: 2,
  },
  stapleChipTop: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  customizeBtn: {
    width: 28,
    height: 28,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stapleName: { fontSize: 13, fontWeight: '700' },
  twoCol: { flexDirection: 'row', gap: 10 },
  flex1: { flex: 1 },
  stepperRow: { flexDirection: 'row', gap: 6 },
  stepperBtn: {
    width: 28,
    height: 28,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  mealList: { gap: 8 },
  mealCardWrap: {
    borderWidth: 1,
    borderRadius: 14,
    padding: 12,
    gap: 8,
  },
  mealCardRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  componentsList: {
    borderTopWidth: 1,
    paddingTop: 8,
    gap: 4,
  },
  componentRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: 8,
  },
  componentName: { fontSize: 12, flex: 1 },
  mealName: { fontSize: 14, fontWeight: '600', marginBottom: 2 },
  deleteBtn: {
    width: 28,
    height: 28,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  modalBackdrop: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.55)',
    justifyContent: 'flex-end',
  },
  modalSheet: {
    borderTopLeftRadius: 22,
    borderTopRightRadius: 22,
    borderWidth: 1,
    padding: 18,
    gap: 12,
    paddingBottom: 28,
  },
  modalActionsRow: {
    flexDirection: 'row',
    gap: 8,
    marginTop: 4,
  },
  modalBtn: {
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 8,
  },
  primaryModalBtn: {
    paddingVertical: 12,
    borderRadius: 12,
    alignItems: 'center',
    marginTop: 4,
  },
  toast: {
    position: 'absolute',
    left: 16,
    right: 16,
    bottom: 14,
    backgroundColor: '#111827',
    borderRadius: 14,
    paddingHorizontal: 14,
    paddingVertical: 10,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 10,
  },
  toastText: { color: '#f9fafb', fontSize: 13, fontWeight: '500', flex: 1 },
  toastActions: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  undoBtn: { paddingHorizontal: 10, paddingVertical: 5, borderRadius: 8 },
  undoBtnText: { color: '#052e16', fontSize: 12, fontWeight: '800' },
});
