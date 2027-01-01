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

interface StagedPhoto {
  id: string;
  uri: string;
  base64: string;
  mimeType: string;
}

interface ChatMessage {
  id: string;
  role: 'user' | 'coach';
  text: string;
  imageUris?: string[];
  cards?: UICard[];
}

export default function CoachScreen() {
  const theme = useAppTheme();
  const scrollRef = useRef<React.ComponentRef<typeof ScrollView>>(null);
  const { summary, applyLedgerUpdate, refresh, confirmMealOption, undoLastMeal } =
    useLedger();

  const [sessionId, setSessionId] = useState<string | null>(null);
  const [input, setInput] = useState('');
  const [stagedPhotos, setStagedPhotos] = useState<StagedPhoto[]>([]);
  const [sending, setSending] = useState(false);
  const [stagingPhoto, setStagingPhoto] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome',
      role: 'coach',
      text: 'Ready when you are. Dictate with the mic, queue one or more meal photos (with optional restaurant/portion notes), or say "undo" to fix the last entry.',
    },
  ]);

  const audioRecorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const recorderState = useAudioRecorderState(audioRecorder);
  const isRecording = recorderState.isRecording;

  const scrollToBottom = () => {
    setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 80);
  };

  const sendMessage = async () => {
    const trimmed = input.trim();
    const photosToSend = [...stagedPhotos];
    if (!trimmed && photosToSend.length === 0) return;

    const defaultPhotoPrompt =
      photosToSend.length > 1
        ? 'Estimate these meal photos so I can confirm or strategize.'
        : 'Estimate this meal photo so I can confirm or strategize.';

    const finalPrompt = trimmed || defaultPhotoPrompt;

    const userMsg: ChatMessage = {
      id: `u_${Date.now()}`,
      role: 'user',
      text: finalPrompt,
      imageUris: photosToSend.length > 0 ? photosToSend.map((p) => p.uri) : undefined,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setStagedPhotos([]);
    setSending(true);
    scrollToBottom();

    try {
      const res = await api.sendChat({
        message: finalPrompt,
        images: photosToSend.map((p) => ({
          base64: p.base64,
          mime_type: p.mimeType,
        })),
        session_id: sessionId,
      });
      setSessionId(res.session_id);
      applyLedgerUpdate(res.log, res.summary);

      // Sync workouts list whenever Coach logs or modifies a workout session
      const touchedWorkout =
        res.cards.some((c) => c.type === 'workout_logged') ||
        res.reply.toLowerCase().includes('workout');
      if (touchedWorkout) {
        void refresh();
      }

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
      // Restore staged photos so the user doesn't lose them on a network error
      if (photosToSend.length > 0) {
        setStagedPhotos(photosToSend);
      }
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

  const stagePhotoUris = async (uris: string[]) => {
    if (uris.length === 0) return;
    setStagingPhoto(true);
    try {
      const processed: StagedPhoto[] = [];
      for (const uri of uris) {
        const resized = await manipulateAsync(
          uri,
          [{ resize: { width: 1024 } }],
          { compress: 0.72, format: SaveFormat.JPEG, base64: true }
        );
        if (resized.base64) {
          processed.push({
            id: `img_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
            uri: resized.uri,
            base64: resized.base64,
            mimeType: 'image/jpeg',
          });
        }
      }
      if (processed.length > 0) {
        setStagedPhotos((prev) => [...prev, ...processed]);
      } else {
        Alert.alert('Photo Error', 'Could not read image data. Please try another photo.');
      }
    } catch (err) {
      Alert.alert(
        'Photo Processing Error',
        err instanceof Error ? err.message : 'Could not prepare the selected photo(s).'
      );
    } finally {
      setStagingPhoto(false);
    }
  };

  const launchLibrary = async () => {
    try {
      const result = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ['images'],
        allowsMultipleSelection: true,
        selectionLimit: 5,
        quality: 0.85,
      });
      if (!result.canceled && result.assets.length > 0) {
        await stagePhotoUris(result.assets.map((a) => a.uri));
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
        await stagePhotoUris([asset.uri]);
      }
    } catch (err) {
      Alert.alert(
        'Camera Error',
        err instanceof Error ? err.message : 'Could not open camera.'
      );
    }
  };

  const openPhotoPicker = () => {
    Alert.alert(
      'Queue Meal Photo(s)',
      'Photos are queued so you can add multiple shots or explain the meal/restaurant before sending.',
      [
        { text: 'Take Photo', onPress: () => void launchCamera() },
        { text: 'Choose from Library', onPress: () => void launchLibrary() },
        { text: 'Cancel', style: 'cancel' },
      ]
    );
  };

  const removeStagedPhoto = (id: string) => {
    setStagedPhotos((prev) => prev.filter((p) => p.id !== id));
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

  const canSend = !sending && !isRecording && !stagingPhoto && (Boolean(input.trim()) || stagedPhotos.length > 0);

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

      {/* Messages + Inline Multi-Photos + Native Generative UI Cards */}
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
              {msg.imageUris && msg.imageUris.length > 0 && (
                <ScrollView
                  horizontal
                  showsHorizontalScrollIndicator={false}
                  contentContainerStyle={styles.chatImageRow}
                >
                  {msg.imageUris.map((uri, idx) => (
                    <Image
                      key={`${msg.id}_img_${idx}`}
                      source={{ uri }}
                      style={
                        msg.imageUris && msg.imageUris.length > 1
                          ? styles.chatImageMulti
                          : styles.chatImage
                      }
                      resizeMode="cover"
                    />
                  ))}
                </ScrollView>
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

      {/* Multi-Photo Staging Tray */}
      {(stagedPhotos.length > 0 || stagingPhoto) && (
        <View
          style={[
            styles.stagingTray,
            { backgroundColor: theme.surface, borderTopColor: theme.border },
          ]}
        >
          <View style={styles.stagingHeader}>
            <Text style={{ color: theme.text, fontSize: 12, fontWeight: '700' }}>
              Queued Photos ({stagedPhotos.length})
            </Text>
            <Text style={{ color: theme.muted, fontSize: 11 }}>
              Add restaurant/meal context or tap Send
            </Text>
          </View>
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={styles.stagedRow}
          >
            {stagedPhotos.map((photo) => (
              <View key={photo.id} style={styles.stagedThumbWrap}>
                <Image
                  source={{ uri: photo.uri }}
                  style={styles.stagedThumb}
                  resizeMode="cover"
                />
                <Pressable
                  onPress={() => removeStagedPhoto(photo.id)}
                  style={styles.removeThumbBtn}
                >
                  <Text style={{ color: '#ffffff', fontSize: 11, fontWeight: '800' }}>
                    ✕
                  </Text>
                </Pressable>
              </View>
            ))}
            <Pressable
              onPress={openPhotoPicker}
              style={[
                styles.addMoreThumb,
                { backgroundColor: theme.surfaceAlt, borderColor: theme.border },
              ]}
            >
              {stagingPhoto ? (
                <ActivityIndicator size="small" color={theme.accent} />
              ) : (
                <Text style={{ color: theme.text, fontSize: 20, fontWeight: '600' }}>
                  +
                </Text>
              )}
            </Pressable>
          </ScrollView>
        </View>
      )}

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
          placeholder={
            stagedPhotos.length > 0
              ? 'Optional: explain photos / restaurant...'
              : 'Log a meal, dictate, or ask Coach...'
          }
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
          disabled={!canSend}
          onPress={() => void sendMessage()}
          style={[
            styles.sendBtn,
            {
              backgroundColor: theme.accent,
              opacity: canSend ? 1 : 0.5,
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
  chatImageRow: { gap: 8 },
  chatImage: { width: 220, height: 165, borderRadius: 12 },
  chatImageMulti: { width: 150, height: 130, borderRadius: 12 },
  cardWrap: { width: '100%' },
  loadingRow: { flexDirection: 'row', alignItems: 'center', gap: 8, padding: 6 },
  stagingTray: {
    borderTopWidth: 1,
    paddingHorizontal: 12,
    paddingVertical: 8,
    gap: 6,
  },
  stagingHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  stagedRow: { gap: 8, alignItems: 'center' },
  stagedThumbWrap: { position: 'relative' },
  stagedThumb: { width: 64, height: 64, borderRadius: 10 },
  removeThumbBtn: {
    position: 'absolute',
    top: -5,
    right: -5,
    width: 20,
    height: 20,
    borderRadius: 10,
    backgroundColor: '#111827',
    alignItems: 'center',
    justifyContent: 'center',
  },
  addMoreThumb: {
    width: 64,
    height: 64,
    borderRadius: 10,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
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
