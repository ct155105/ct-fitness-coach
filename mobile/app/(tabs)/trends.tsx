import React from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';

import { useLedger } from '@/src/context/LedgerContext';
import { useAppTheme } from '@/src/theme';

export default function TrendsScreen() {
  const theme = useAppTheme();
  const { summary, workouts } = useLedger();

  return (
    <ScrollView
      style={[styles.root, { backgroundColor: theme.bg }]}
      contentContainerStyle={styles.scroll}
    >
      <Text style={[styles.mutedText, { color: theme.muted }]}>
        Epic 3 Preview · Weekly Synthesis
      </Text>
      <Text style={[styles.heading, { color: theme.text }]}>
        Nutrition & Training Trends
      </Text>

      <View
        style={[
          styles.card,
          { backgroundColor: theme.surface, borderColor: theme.border },
        ]}
      >
        <Text style={[styles.cardTitle, { color: theme.text }]}>
          Current Snapshot
        </Text>
        <Text style={[styles.body, { color: theme.muted }]}>
          Today: {summary ? `${Math.round(summary.consumed.calories)} kcal, ${summary.consumed.protein_g}g protein` : 'Loading...'}
        </Text>
        <Text style={[styles.body, { color: theme.muted }]}>
          Logged Life Time workouts: {workouts.length}
        </Text>
      </View>

      <View
        style={[
          styles.card,
          { backgroundColor: theme.surface, borderColor: theme.border },
        ]}
      >
        <Text style={[styles.cardTitle, { color: theme.blue }]}>
          Coming in Epic 3
        </Text>
        <Text style={[styles.body, { color: theme.muted }]}>
          • 7-day calorie intake vs. Pixel Watch burn target (-500 kcal cut consistency)
        </Text>
        <Text style={[styles.body, { color: theme.muted }]}>
          • Daily 180–200g protein & 40–50g early-anchor hit rate
        </Text>
        <Text style={[styles.body, { color: theme.muted }]}>
          • Rolling morning weight trend & Life Time lift progression
        </Text>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  scroll: { padding: 16, gap: 14 },
  heading: { fontSize: 22, fontWeight: '800', letterSpacing: -0.3 },
  mutedText: { fontSize: 12 },
  card: { borderWidth: 1, borderRadius: 16, padding: 16, gap: 8 },
  cardTitle: { fontSize: 15, fontWeight: '700' },
  body: { fontSize: 13, lineHeight: 19 },
});
