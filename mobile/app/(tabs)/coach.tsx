import React, { useState } from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import * as ImagePicker from 'expo-image-picker';

import { api } from '@/src/api';
import { GenUICardRenderer } from '@/src/components/cards/GenUICardRenderer';
import { useLedger } from '@/src/context/LedgerContext';
import { useAppTheme } from '@/src/theme';
import type { UICard } from '@/src/types';

interface ChatMessage {
  id: string;
  role: 'user' | 'coach';
  text: string;
  cards?: UICard[];
}

export default function CoachScreen() {
  const theme = useAppTheme();
  const { summary, applyLedgerUpdate, confirmMealOption, undoLastMeal } =
    useLedger();

  const [sessionId, setSessionId] = useState<string | null>(null);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome',
      role: 'coach',
      text: 'Ready when you are. Tell me what you ate, snap a meal photo to strategize or log, or say "undo" to fix the last entry.',
    },
  ]);

  const sendMessage = async (
    text: string,
    imageBase64?: string,
    imageMimeType?: string
  ) => {
    const trimmed = text.trim();
    if (!trimmed && !imageBase64) return;

    const userMsg: ChatMessage = {
      id: `u_${Date.now()}`,
      role: 'user',
      text: imageBase64
        ? trimmed || '📷 Sent a meal photo'
        : trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setSending(true);

    try {
      const res = await api.sendChat({
        message: trimmed || 'Please estimate this meal photo for confirmation.',
        image_base64: imageBase64,
        image_mime_type: imageMimeType,
        session_id: sessionId,
      });
      setSessionId(res.session_id);
      applyLedgerUpdate(res.log, res.summary);
      setMessages((prev) => [
        ...prev,
        {
          id: `c_${Date.now()}`,
          role: 'coach',
          text: res.reply,
          cards: res.cards,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e_${Date.now()}`,
          role: 'coach',
          text: `Couldn't reach coach: ${err instanceof Error ? err.message : 'Unknown error'}`,
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  const pickMealPhoto = async () => {
    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      base64: true,
      quality: 0.6,
    });
    const asset = !result.canceled ? result.assets[0] : undefined;
    if (asset?.base64) {
      await sendMessage(
        input || 'Estimate this meal photo so I can confirm or strategize.',
        asset.base64,
        asset.mimeType || 'image/jpeg'
      );
    }
  };

  return (
    <KeyboardAvoidingView
      style={[styles.root, { backgroundColor: theme.bg }]}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      keyboardVerticalOffset={90}
    >
      {/* Pinned Live Macro Header */}
      {summary && (
        <View
          style={[
            styles.macroHeader,
            { backgroundColor: theme.surface, borderBottomColor: theme.border },
          ]}
        >
          <Text style={[styles.headerStat, { color: theme.text }]}>
            {Math.round(summary.remaining_calories)} kcal left ({summary.phase})
          </Text>
          <Text style={[styles.headerStat, { color: theme.blue }]}>
            {summary.consumed.protein_g}g / {summary.protein_target_min}g P
          </Text>
        </View>
      )}

      {/* Messages + Inline Native Generative UI Cards */}
      <ScrollView contentContainerStyle={styles.thread}>
        {messages.map((msg) => (
          <View
            key={msg.id}
            style={[
              styles.msgBlock,
              msg.role === 'user' ? styles.alignEnd : styles.alignStart,
            ]}
          >
            <View
              style={[
                styles.bubble,
                msg.role === 'user'
                  ? { backgroundColor: theme.blue }
                  : {
                      backgroundColor: theme.surface,
                      borderColor: theme.border,
                      borderWidth: 1,
                    },
              ]}
            >
              <Text
                style={{
                  color: msg.role === 'user' ? '#ffffff' : theme.text,
                  fontSize: 14,
                  lineHeight: 20,
                }}
              >
                {msg.text}
              </Text>
            </View>

            {msg.cards &&
              msg.cards.map((card, idx) => (
                <View key={`${msg.id}_card_${idx}`} style={styles.cardWrap}>
                  <GenUICardRenderer
                    card={card}
                    onConfirmMeal={confirmMealOption}
                    onUndoMeal={undoLastMeal}
                  />
                </View>
              ))}
          </View>
        ))}

        {sending && (
          <View style={styles.loadingRow}>
            <ActivityIndicator size="small" color={theme.accent} />
            <Text style={{ color: theme.muted, fontSize: 12 }}>
              Coach is checking staples & USDA...
            </Text>
          </View>
        )}
      </ScrollView>

      {/* Composer */}
      <View
        style={[
          styles.composer,
          { backgroundColor: theme.surface, borderTopColor: theme.border },
        ]}
      >
        <Pressable
          onPress={() => void pickMealPhoto()}
          style={[styles.photoBtn, { backgroundColor: theme.surfaceAlt }]}
        >
          <Text style={{ fontSize: 16 }}>📷</Text>
        </Pressable>
        <TextInput
          value={input}
          onChangeText={setInput}
          placeholder="Log a meal, weight, or ask Coach..."
          placeholderTextColor={theme.muted}
          style={[
            styles.input,
            {
              color: theme.text,
              backgroundColor: theme.surfaceAlt,
            },
          ]}
          onSubmitEditing={() => void sendMessage(input)}
          returnKeyType="send"
        />
        <Pressable
          disabled={sending}
          onPress={() => void sendMessage(input)}
          style={[styles.sendBtn, { backgroundColor: theme.accent }]}
        >
          <Text style={{ color: '#052e16', fontWeight: '800', fontSize: 13 }}>
            Send
          </Text>
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  macroHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderBottomWidth: 1,
  },
  headerStat: { fontSize: 13, fontWeight: '700', fontVariant: ['tabular-nums'] },
  thread: { padding: 14, gap: 10, paddingBottom: 24 },
  msgBlock: { maxWidth: '90%' },
  alignEnd: { alignSelf: 'flex-end' },
  alignStart: { alignSelf: 'flex-start', width: '92%' },
  bubble: { borderRadius: 16, paddingHorizontal: 13, paddingVertical: 10 },
  cardWrap: { width: '100%' },
  loadingRow: { flexDirection: 'row', alignItems: 'center', gap: 8, padding: 6 },
  composer: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    padding: 10,
    borderTopWidth: 1,
  },
  photoBtn: {
    width: 40,
    height: 40,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
  },
  input: {
    flex: 1,
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
  },
  sendBtn: {
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 12,
  },
});
