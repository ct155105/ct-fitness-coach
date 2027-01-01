import React, { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { useAppTheme } from '../../theme';
import type {
  MealComponent,
  MealOptionItem,
  PhotoConfirmCard,
  UICard,
} from '../../types';

interface Props {
  card: UICard;
  onConfirmMeal: (payload: {
    name: string;
    calories: number;
    protein_g: number;
    carbs_g: number;
    fat_g: number;
    scale?: number;
    source?: 'staple' | 'usda' | 'manual';
    staple_id?: string | null;
    components?: MealComponent[];
    notes?: string | null;
  }) => Promise<void>;
  onUndoMeal: () => Promise<void>;
}

function PhotoConfirmCardView({
  card,
  onConfirmMeal,
}: {
  card: PhotoConfirmCard;
  onConfirmMeal: Props['onConfirmMeal'];
}) {
  const theme = useAppTheme();
  const [scale, setScale] = useState(1.0);
  const [status, setStatus] = useState<'pending' | 'logged' | 'strategize'>(
    'pending'
  );

  const scaledCal = Math.round(card.calories * scale);
  const scaledProt = Math.round(card.protein_g * scale * 10) / 10;
  const scaledCarb = Math.round(card.carbs_g * scale * 10) / 10;
  const scaledFat = Math.round(card.fat_g * scale * 10) / 10;

  return (
    <View
      style={[
        styles.card,
        { backgroundColor: theme.surface, borderColor: theme.accent },
      ]}
    >
      <View style={styles.rowBetween}>
        <Text style={[styles.cardTitle, { color: theme.text }]}>
          Meal Photo Estimate
        </Text>
        <Text style={[styles.badgeText, { color: theme.muted }]}>
          Confirm to Log
        </Text>
      </View>

      <Text style={[styles.itemName, { color: theme.text }]}>{card.name}</Text>
      <Text style={[styles.macros, { color: theme.muted }]}>
        {scaledCal} kcal · {scaledProt}g P · {scaledCarb}g C · {scaledFat}g F
      </Text>

      {card.items.length > 0 && (
        <View style={styles.breakdownList}>
          {card.items.map((item, idx) => (
            <Text
              key={`${item.name}_${idx}`}
              style={[styles.subText, { color: theme.muted }]}
            >
              • {item.name}: {Math.round(item.calories * scale)} kcal,{' '}
              {Math.round(item.protein_g * scale)}g P
            </Text>
          ))}
        </View>
      )}

      {status === 'pending' ? (
        <>
          <View style={styles.scaleRow}>
            <Text style={[styles.subText, { color: theme.muted }]}>
              Portion:
            </Text>
            {card.scale_options.map((sc) => {
              const active = scale === sc;
              return (
                <Pressable
                  key={sc}
                  onPress={() => setScale(sc)}
                  style={[
                    styles.scaleBtn,
                    {
                      backgroundColor: active ? theme.blue : theme.surfaceAlt,
                    },
                  ]}
                >
                  <Text
                    style={{
                      color: active ? '#ffffff' : theme.text,
                      fontSize: 12,
                      fontWeight: '600',
                    }}
                  >
                    {sc}x
                  </Text>
                </Pressable>
              );
            })}
          </View>

          <View style={styles.actionRow}>
            <Pressable
              onPress={async () => {
                await onConfirmMeal({
                  name: card.name,
                  calories: card.calories,
                  protein_g: card.protein_g,
                  carbs_g: card.carbs_g,
                  fat_g: card.fat_g,
                  scale,
                  source: 'usda',
                  components:
                    card.items.length > 1
                      ? card.items.map((item) => ({
                          name: item.name,
                          quantity: 1,
                          unit: 'portion',
                          calories: item.calories,
                          protein_g: item.protein_g,
                          carbs_g: item.carbs_g,
                          fat_g: item.fat_g,
                          source: item.source,
                        }))
                      : undefined,
                  notes: card.notes,
                });
                setStatus('logged');
              }}
              style={[styles.primaryBtn, { backgroundColor: theme.accent }]}
            >
              <Text style={styles.primaryBtnText}>Log Meal</Text>
            </Pressable>

            <Pressable
              onPress={() => setStatus('strategize')}
              style={[
                styles.secondaryBtn,
                {
                  backgroundColor: theme.surfaceAlt,
                  borderColor: theme.border,
                },
              ]}
            >
              <Text style={{ color: theme.text, fontSize: 12, fontWeight: '600' }}>
                Just Strategize
              </Text>
            </Pressable>
          </View>
        </>
      ) : (
        <View
          style={[
            styles.statusBanner,
            {
              backgroundColor:
                status === 'logged' ? theme.accentSoft : theme.surfaceAlt,
            },
          ]}
        >
          <Text
            style={{
              color: status === 'logged' ? theme.accentInk : theme.muted,
              fontSize: 12,
              fontWeight: '600',
            }}
          >
            {status === 'logged'
              ? `✓ Logged (${scaledCal} kcal · ${scaledProt}g P)`
              : 'Skipped logging — kept for plate strategy only'}
          </Text>
        </View>
      )}
    </View>
  );
}

export function GenUICardRenderer({
  card,
  onConfirmMeal,
  onUndoMeal,
}: Props) {
  const theme = useAppTheme();
  const [selectedOption, setSelectedOption] = useState<string | null>(null);
  const [undone, setUndone] = useState(false);

  if (card.type === 'photo_confirm') {
    return (
      <PhotoConfirmCardView card={card} onConfirmMeal={onConfirmMeal} />
    );
  }

  if (card.type === 'meal_options') {
    const handlePick = async (opt: MealOptionItem) => {
      await onConfirmMeal({
        name: opt.name,
        calories: opt.calories,
        protein_g: opt.protein_g,
        carbs_g: opt.carbs_g,
        fat_g: opt.fat_g,
        source: opt.source,
        staple_id: opt.staple_id,
      });
      setSelectedOption(opt.name);
    };

    return (
      <View
        style={[
          styles.card,
          { backgroundColor: theme.surface, borderColor: theme.border },
        ]}
      >
        <Text style={[styles.cardTitle, { color: theme.text }]}>
          {card.title}
        </Text>
        <View style={styles.optionList}>
          {card.options.map((opt, idx) => {
            const isPicked = selectedOption === opt.name;
            return (
              <Pressable
                key={`${opt.name}_${idx}`}
                disabled={selectedOption !== null}
                onPress={() => void handlePick(opt)}
                style={[
                  styles.optionRow,
                  {
                    backgroundColor: isPicked
                      ? theme.accentSoft
                      : theme.surfaceAlt,
                    borderColor: isPicked ? theme.accent : theme.border,
                  },
                ]}
              >
                <View style={{ flex: 1 }}>
                  <Text
                    style={{
                      color: theme.text,
                      fontSize: 13,
                      fontWeight: '600',
                    }}
                  >
                    {opt.name}
                  </Text>
                  <Text style={[styles.subText, { color: theme.muted }]}>
                    {opt.serving_description} · {opt.calories} kcal ·{' '}
                    {opt.protein_g}g P
                  </Text>
                </View>
                <Text
                  style={{
                    color: isPicked ? theme.accentInk : theme.blue,
                    fontSize: 12,
                    fontWeight: '700',
                  }}
                >
                  {isPicked ? '✓ Logged' : 'Log'}
                </Text>
              </Pressable>
            );
          })}
        </View>
      </View>
    );
  }

  if (card.type === 'meal_logged') {
    return (
      <View
        style={[
          styles.card,
          { backgroundColor: theme.surface, borderColor: theme.accent },
        ]}
      >
        <View style={styles.rowBetween}>
          <Text style={[styles.cardTitle, { color: theme.accent }]}>
            {undone ? 'Entry Removed' : '✓ Meal Logged'}
          </Text>
          {card.can_undo && !undone && (
            <Pressable
              onPress={async () => {
                await onUndoMeal();
                setUndone(true);
              }}
              style={[
                styles.scaleBtn,
                { backgroundColor: theme.surfaceAlt },
              ]}
            >
              <Text style={{ color: theme.text, fontSize: 12, fontWeight: '600' }}>
                Undo
              </Text>
            </Pressable>
          )}
        </View>
        <Text style={[styles.itemName, { color: theme.text }]}>
          {card.meal.name}
        </Text>
        <Text style={[styles.macros, { color: theme.muted }]}>
          {card.meal.calories} kcal · {card.meal.protein_g}g P ·{' '}
          {card.meal.carbs_g}g C · {card.meal.fat_g}g F
        </Text>
        {card.meal.components && card.meal.components.length > 0 && (
          <View style={styles.breakdownList}>
            {card.meal.components.map((comp, idx) => (
              <Text
                key={`${card.meal.id}_comp_${idx}`}
                style={[styles.subText, { color: theme.muted }]}
              >
                • {comp.quantity} {comp.unit} {comp.name}: {comp.calories} kcal ·{' '}
                {comp.protein_g}g P
              </Text>
            ))}
          </View>
        )}
        <Text style={[styles.subText, { color: theme.muted }]}>
          Remaining today: {card.summary.remaining_calories} kcal ·{' '}
          {card.summary.remaining_protein_min}g min P
        </Text>
      </View>
    );
  }

  if (card.type === 'workout_logged') {
    return (
      <View
        style={[
          styles.card,
          { backgroundColor: theme.surface, borderColor: theme.blue },
        ]}
      >
        <Text style={[styles.cardTitle, { color: theme.blue }]}>
          ✓ Workout Logged ({card.workout.location})
        </Text>
        <Text style={[styles.itemName, { color: theme.text }]}>
          {card.workout.title}
        </Text>
        <Text style={[styles.subText, { color: theme.muted }]}>
          {card.workout.exercises.length} exercise(s) saved for{' '}
          {card.workout.date}
        </Text>
      </View>
    );
  }

  // macro_snapshot
  return (
    <View
      style={[
        styles.card,
        { backgroundColor: theme.surface, borderColor: theme.border },
      ]}
    >
      <Text style={[styles.cardTitle, { color: theme.text }]}>
        Daily Macro Snapshot ({card.summary.phase})
      </Text>
      <Text style={[styles.macros, { color: theme.muted }]}>
        {card.summary.consumed.calories} /{' '}
        {card.summary.effective_calorie_target} kcal (
        {card.summary.remaining_calories} left)
      </Text>
      <Text style={[styles.macros, { color: theme.blue }]}>
        Protein: {card.summary.consumed.protein_g}g /{' '}
        {card.summary.protein_target_min}–{card.summary.protein_target_max}g
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    borderWidth: 1,
    borderRadius: 16,
    padding: 12,
    gap: 6,
    marginTop: 6,
  },
  rowBetween: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  cardTitle: {
    fontSize: 13,
    fontWeight: '700',
  },
  badgeText: {
    fontSize: 12,
  },
  itemName: {
    fontSize: 14,
    fontWeight: '600',
  },
  macros: {
    fontSize: 12,
    fontVariant: ['tabular-nums'],
  },
  subText: {
    fontSize: 12,
  },
  breakdownList: {
    gap: 2,
    marginTop: 2,
  },
  scaleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginTop: 4,
  },
  scaleBtn: {
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 8,
  },
  actionRow: {
    flexDirection: 'row',
    gap: 8,
    marginTop: 6,
  },
  primaryBtn: {
    flex: 1,
    paddingVertical: 10,
    borderRadius: 10,
    alignItems: 'center',
  },
  primaryBtnText: {
    color: '#052e16',
    fontSize: 13,
    fontWeight: '700',
  },
  secondaryBtn: {
    flex: 1,
    paddingVertical: 10,
    borderRadius: 10,
    borderWidth: 1,
    alignItems: 'center',
  },
  statusBanner: {
    padding: 8,
    borderRadius: 10,
    marginTop: 4,
  },
  optionList: {
    gap: 8,
    marginTop: 4,
  },
  optionRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    padding: 10,
    borderRadius: 12,
    borderWidth: 1,
  },
});
