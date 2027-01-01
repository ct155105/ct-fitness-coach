import React, { useRef, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Image,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import {
  RecordingPresets,
  requestRecordingPermissionsAsync,
  setAudioModeAsync,
  useAudioRecorder,
  useAudioRecorderState,
} from 'expo-audio';
import { File } from 'expo-file-system';
import { SaveFormat, manipulateAsync } from 'expo-image-manipulator';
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
  imageUri?: string;
  cards?: UICard[];
}

export default function CoachScreen() {
  const theme = useAppTheme();
  const scrollRef = useRef<React.ComponentRef<typeof ScrollView>>(null);
  const { summary, applyLedgerUpdate, confirmMealOption, undoLastMeal } =
    useLedger();

  const [sessionId, setSessionId] = useState<string | null>(null);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome',
      role: 'coach',
      text: 'Ready when you are. Dictate with the mic, snap a meal photo to strategize or log, or say "undo" to fix the last entry.',
    },
  ]);

  const audioRecorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const recorderState = useAudioRecorderState(audioRecorder);
  const isRecording = recorderState.isRecording;

  const scrollToBottom = () => {
    setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 80);
  };

  const sendMessage = async (
    text: string,
    imageBase64?: string,
    imageMimeType?: string,
    imageUri?: string
  ) => {
    const trimmed = text.trim();
    if (!trimmed && !imageBase64) return;

    const userMsg: ChatMessage = {
      id: `u_${Date.now()}`,
      role: 'user',
      text: trimmed || (imageBase64 ? 'Estimate this meal photo' : ''),
      imageUri,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setSending(true);
    scrollToBottom();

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
      scrollToBottom();
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e_${Date.now()}`,
          role: 'coach',
          text: `Couldn't reach coach: ${err instanceof Error ? err.message : 'Unknown error'}`,
        },
      ]);
      scrollToBottom();
    } finally {
      setSending(false);
    }
  };

  const processAndSendPhoto = async (uri: string) => {
    try {
      // Downscale high-res phone photos to max 1024px JPEG (~120KB) for fast cellular upload
      const resized = await manipulateAsync(
        uri,
        [{ resize: { width: 1024 } }],
        { compress: 0.72, format: SaveFormat.JPEG, base64: true }
      );
      if (!resized.base64) {
        Alert.alert('Photo Error', 'Could not read image data. Please try another photo.');
        return;
      }
      await sendMessage(
        input || 'Estimate this meal photo so I can confirm or strategize.',
        resized.base64,
        'image/jpeg',
        resized.uri
      );
    } catch (err) {
      Alert.alert(
        'Photo Upload Error',
        err instanceof Error ? err.message : 'Could not process the selected photo.'
      );
    }
  };

  const launchLibrary = async () => {
    try {
      const result = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ['images'],
        quality: 0.85,
      });
      const asset = !result.canceled ? result.assets[0] : undefined;
      if (asset?.uri) {
        await processAndSendPhoto(asset.uri);
      }
    } catch (err) {
      Alert.alert(
        'Gallery Error',
        err instanceof Error ? err.message : 'Could not open photo library.'
      );
    }
  };

  const launchCamera = async () => {
    try {
      const perm = await ImagePicker.requestCameraPermissionsAsync();
      if (!perm.granted) {
        Alert.alert('Camera Permission', 'Allow camera access to snap meal photos.');
        return;
      }
      const result = await ImagePicker.launchCameraAsync({
        mediaTypes: ['images'],
        quality: 0.85,
      });
      const asset = !result.canceled ? result.assets[0] : undefined;
      if (asset?.uri) {
        await processAndSendPhoto(asset.uri);
      }
    } catch (err) {
      Alert.alert(
        'Camera Error',
        err instanceof Error ? err.message : 'Could not open camera.'
      );
    }
  };

  const openPhotoPicker = () => {
    Alert.alert('Meal Photo', 'Choose how to add a meal photo:', [
      { text: 'Take Photo', onPress: () => void launchCamera() },
      { text: 'Choose from Library', onPress: () => void launchLibrary() },
      { text: 'Cancel', style: 'cancel' },
    ]);
  };

  const toggleVoiceRecording = async () => {
    if (transcribing) return;

    if (isRecording) {
      try {
        await audioRecorder.stop();
        const uri = audioRecorder.uri;
        if (!uri) {
          Alert.alert('Voice Error', 'No recording file was captured.');
          return;
        }
        setTranscribing(true);
        const audioBase64 = await new File(uri).base64();
        const { text } = await api.transcribeAudio(audioBase64, 'audio/m4a');
        if (text) {
          setInput((prev) => (prev.trim() ? `${prev.trim()} ${text}` : text));
        }
      } catch (err) {
        Alert.alert(
          'Transcription Error',
          err instanceof Error ? err.message : 'Could not transcribe voice note.'
        );
      } finally {
        setTranscribing(false);
      }
      return;
    }

    try {
      const perm = await requestRecordingPermissionsAsync();
      if (!perm.granted) {
        Alert.alert('Microphone Permission', 'Allow microphone access for voice dictation.');
        return;
      }
      await setAudioModeAsync({
        allowsRecording: true,
        playsInSilentMode: true,
      });
      await audioRecorder.prepareToRecordAsync();
      audioRecorder.record();
    } catch (err) {
      Alert.alert(
        'Microphone Error',
        err instanceof Error ? err.message : 'Could not start recording.'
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

      {/* Messages + Inline Photos + Native Generative UI Cards */}
      <ScrollView ref={scrollRef} contentContainerStyle={styles.thread}>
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
              {msg.imageUri && (
                <Image
                  source={{ uri: msg.imageUri }}
                  style={styles.chatImage}
                  resizeMode="cover"
                />
              )}
              {!!msg.text && (
                <Text
                  style={{
                    color: msg.role === 'user' ? '#ffffff' : theme.text,
                    fontSize: 14,
                    lineHeight: 20,
                  }}
                >
                  {msg.text}
                </Text>
              )}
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

      {/* Voice Status Banner */}
      {(isRecording || transcribing) && (
        <View
          style={[
            styles.voiceBanner,
            {
              backgroundColor: isRecording ? theme.danger : theme.surfaceAlt,
            },
          ]}
        >
          <Text
            style={{
              color: isRecording ? '#ffffff' : theme.text,
              fontSize: 12,
              fontWeight: '700',
            }}
          >
            {isRecording
              ? '🎙 Recording... tap ⏹ to drop transcript into input box'
              : 'Transcribing voice note with Gemini Helium...'}
          </Text>
        </View>
      )}

      {/* Composer */}
      <View
        style={[
          styles.composer,
          { backgroundColor: theme.surface, borderTopColor: theme.border },
        ]}
      >
        <Pressable
          disabled={sending || isRecording}
          onPress={openPhotoPicker}
          style={[styles.iconBtn, { backgroundColor: theme.surfaceAlt }]}
        >
          <Text style={{ fontSize: 16 }}>📷</Text>
        </Pressable>

        <Pressable
          disabled={sending || transcribing}
          onPress={() => void toggleVoiceRecording()}
          style={[
            styles.iconBtn,
            {
              backgroundColor: isRecording ? theme.danger : theme.surfaceAlt,
            },
          ]}
        >
          {transcribing ? (
            <ActivityIndicator size="small" color={theme.accent} />
          ) : (
            <Text style={{ fontSize: 16 }}>{isRecording ? '⏹' : '🎙'}</Text>
          )}
        </Pressable>

        <TextInput
          value={input}
          onChangeText={setInput}
          placeholder="Log a meal, dictate, or ask Coach..."
          placeholderTextColor={theme.muted}
          multiline
          style={[
            styles.input,
            {
              color: theme.text,
              backgroundColor: theme.surfaceAlt,
            },
          ]}
        />

        <Pressable
          disabled={sending || isRecording || !input.trim()}
          onPress={() => void sendMessage(input)}
          style={[
            styles.sendBtn,
            {
              backgroundColor: theme.accent,
              opacity: sending || isRecording || !input.trim() ? 0.5 : 1,
            },
          ]}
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
  bubble: { borderRadius: 16, paddingHorizontal: 13, paddingVertical: 10, gap: 8 },
  chatImage: {
    width: 220,
    height: 165,
    borderRadius: 12,
  },
  cardWrap: { width: '100%' },
  loadingRow: { flexDirection: 'row', alignItems: 'center', gap: 8, padding: 6 },
  voiceBanner: {
    paddingHorizontal: 14,
    paddingVertical: 7,
    alignItems: 'center',
  },
  composer: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: 8,
    padding: 10,
    borderTopWidth: 1,
  },
  iconBtn: {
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
    maxHeight: 110,
  },
  sendBtn: {
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 12,
  },
});
