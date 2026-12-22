import React, {useEffect, useRef, useState} from 'react';
import {
  ActivityIndicator,
  Alert,
  Animated,
  AppState,
  Easing,
  KeyboardAvoidingView,
  PermissionsAndroid,
  Platform,
  Pressable,
  ScrollView,
  StatusBar,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import {SafeAreaProvider, SafeAreaView} from 'react-native-safe-area-context';
import Sound from 'react-native-nitro-sound';
import AsyncStorage from '@react-native-async-storage/async-storage';
import {
  errorCodes,
  isErrorWithCode,
  keepLocalCopy,
  pick,
  types,
} from '@react-native-documents/picker';

type Message = {
  id: string;
  text: string;
  sender: 'user' | 'assistant';
  time: string;
  audioUrl?: string;
};

type Lang = 'ur' | 'en';
type Doc = {id: string; name: string; at?: string};
type Reply = {answer: string; audioUrl?: string};

type SelectedFile = {
  uri: string;
  name: string | null;
  type: string | null;
  fileCopyUri?: string | null;
};

const C = {
  bg: '#0C1220',
  surface: '#151D30',
  surfaceHi: '#1D2740',
  line: '#26314D',
  text: '#EEF2FA',
  muted: '#8C98B4',
  accent: '#F5B544',
  accentInk: '#2A1D00',
  user: '#2B4FD8',
  ok: '#5BD6A4',
};

const T = {
  en: {
    name: 'English',
    pickHint: 'Continue in English',
    brand: 'Awaaz AI',
    status: 'Online',
    newChat: 'New chat',
    switchTo: 'اردو',
    greeting: 'Hello',
    sub: 'Speak or type. Ask me anything, in Urdu or English.',
    docReady: 'Ask me about your document, by voice or text.',
    placeholder: 'Ask anything…',
    placeholderDoc: 'Ask about your document…',
    listening: 'Listening… tap ■ below to send',
    noSpeech: "I couldn't hear anything. Please try again.",
    micDenied: 'Microphone permission is needed for voice.',
    docTitle: 'Add your document',
    docSub: 'Upload up to 3 PDF or text files at a time. I will answer from them only.',
    pick: 'Choose file',
    uploading: 'Uploading and processing document…',
    uploadFail: 'Could not upload. Check the connection and try again.',
    skip: 'Continue without a document',
    addDoc: 'Add document',
    selectHint: 'Tap a document to select it.',
    delete: 'Delete',
    cancel: 'Cancel',
    deleteTitle: 'Delete document?',
    deleteMsg: (n: string) =>
      `"${n}" and all its data will be permanently removed.`,
    deleteFail: 'Could not delete. Please try again.',
    needDoc: 'Please add a document first, then ask your question.',
    failReply: 'Could not get an answer. Please try again.',
    retry: 'Retry',
    serverDown: (url: string) =>
      `Cannot reach the server at ${url}.\nStart FastAPI, and with a USB cable run:\nadb reverse tcp:8000 tcp:8000`,
    prompts: [
      'Summarize this document',
      'What are the key points?',
      'List the main topics',
    ],
  },
  ur: {
    name: 'اردو',
    pickHint: 'اردو میں جاری رکھیں',
    brand: 'آواز AI',
    status: 'آن لائن',
    newChat: 'نئی چیٹ',
    switchTo: 'English',
    greeting: 'السلام علیکم',
    sub: 'بول کر یا لکھ کر پوچھیں۔ میں اردو اور انگریزی دونوں سمجھتا ہوں۔',
    docReady: 'اپنی دستاویز کے بارے میں بول کر یا لکھ کر پوچھیں۔',
    placeholder: 'کچھ بھی پوچھیں…',
    placeholderDoc: 'اپنی دستاویز کے بارے میں پوچھیں…',
    listening: 'سن رہا ہوں… بھیجنے کے لیے نیچے ■ دبائیں',
    noSpeech: 'کچھ سنائی نہیں دیا۔ دوبارہ کوشش کریں۔',
    micDenied: 'آواز کے لیے مائیکروفون کی اجازت درکار ہے۔',
    docTitle: 'اپنی دستاویز شامل کریں',
    docSub:
      'ایک وقت میں زیادہ سے زیادہ 3 PDF یا ٹیکسٹ فائلیں اپ لوڈ کریں۔ میں صرف انہی میں سے جواب دوں گا۔',
    pick: 'فائل منتخب کریں',
    uploading: 'دستاویز اپ لوڈ اور پروسیس ہو رہی ہے…',
    uploadFail: 'اپ لوڈ نہیں ہو سکی۔ انٹرنیٹ دیکھیں اور دوبارہ کوشش کریں۔',
    skip: 'دستاویز کے بغیر جاری رکھیں',
    addDoc: 'دستاویز شامل کریں',
    selectHint: 'دستاویز منتخب کرنے کے لیے اس پر ٹیپ کریں۔',
    delete: 'حذف کریں',
    cancel: 'منسوخ',
    deleteTitle: 'دستاویز حذف کریں؟',
    deleteMsg: (n: string) =>
      `"${n}" اور اس کا تمام ڈیٹا ہمیشہ کے لیے مٹا دیا جائے گا۔`,
    deleteFail: 'حذف نہیں ہو سکا۔ دوبارہ کوشش کریں۔',
    needDoc: 'پہلے کوئی دستاویز شامل کریں، پھر سوال پوچھیں۔',
    failReply: 'جواب نہیں مل سکا۔ دوبارہ کوشش کریں۔',
    retry: 'دوبارہ کوشش',
    serverDown: (url: string) =>
      `سرور تک رسائی نہیں ہو سکی: ${url}\nFastAPI چلائیں، اور USB کیبل کے ساتھ یہ چلائیں:\nadb reverse tcp:8000 tcp:8000`,
    prompts: [
      'اس دستاویز کا خلاصہ بتائیں',
      'اہم نکات کیا ہیں؟',
      'اہم موضوعات کی فہرست دیں',
    ],
  },
};

const isUrdu = (text: string) => /[\u0600-\u06FF]/.test(text);

// USB cable setup (phone connected with a wire):
//   1) Start FastAPI on the PC.
//   2) Run once after every connect:  adb reverse tcp:8000 tcp:8000
//   3) Keep 127.0.0.1 below. It then points to the PC through the cable.
// WiFi setup instead: use the PC's LAN IP (e.g. http://192.168.0.77:8000)
// and start FastAPI with --host 0.0.0.0.
// ngrok: paste the https URL printed by `ngrok http 8000` (NO trailing slash).
// It changes every time ngrok is restarted on the free plan.
const API_URL = 'https://3e25-103-137-71-34.ngrok-free.app';

// ngrok's free plan shows a "Visit Site" warning page to browser-like
// clients. This header skips it so the app receives the real JSON/audio.
const EXTRA_HEADERS: Record<string, string> = {
  'ngrok-skip-browser-warning': 'true',
};

// ---------------------------------------------------------------
// Per-installation id. The backend uses it so each user only sees
// the documents they uploaded themselves.
// ---------------------------------------------------------------
const CLIENT_ID_KEY = 'awaaz:client-id';
let cachedClientId: string | null = null;

function makeId(): string {
  const cryptoApi = (globalThis as any).crypto;

  if (cryptoApi && typeof cryptoApi.getRandomValues === 'function') {
    const bytes = new Uint8Array(16);
    cryptoApi.getRandomValues(bytes);
    return Array.from(bytes, (b: number) =>
      b.toString(16).padStart(2, '0'),
    ).join('');
  }

  // Fallback when no crypto polyfill is installed.
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
    const r = Math.floor(Math.random() * 16);
    return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16);
  });
}

async function getClientId(): Promise<string> {
  if (cachedClientId) {
    return cachedClientId;
  }

  try {
    const saved = await AsyncStorage.getItem(CLIENT_ID_KEY);

    if (saved) {
      cachedClientId = saved;
      return saved;
    }
  } catch (error) {
    console.warn('[CLIENT] Could not read client id:', error);
  }

  const id = makeId();
  cachedClientId = id;

  try {
    await AsyncStorage.setItem(CLIENT_ID_KEY, id);
  } catch (error) {
    console.warn('[CLIENT] Could not save client id:', error);
  }

  return id;
}

// Removes Markdown symbols (##, **, *, `) so chat text looks clean.
const cleanText = (text: string): string =>
  text
    .replace(/^\s{0,3}#{1,6}\s*/gm, '')
    .replace(/(\*\*|__)([\s\S]+?)\1/g, '$2')
    .replace(/^\s*[*-]\s+/gm, '• ')
    .replace(/\*([^*\s][^*]*?)\*/g, '$1')
    .replace(/`([^`]*)`/g, '$1')
    .replace(/\n{3,}/g, '\n\n')
    .trim();

const USE_MOCK = false;
const MAX_DOCS = 3; // files per upload batch (backend limit)
const STORE_KEY = 'awaaz:v1';
const UPLOAD_TIMEOUT_MS = 300000;
const UPLOAD_CONCURRENCY = 2;

async function fetchTimeout(
  url: string,
  init: RequestInit,
  ms: number,
): Promise<Response> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), ms);

  try {
    const clientId = await getClientId();

    return await fetch(url, {
      ...init,
      headers: {
        ...EXTRA_HEADERS,
        'X-Client-Id': clientId,
        ...((init.headers as Record<string, string> | undefined) ?? {}),
      },
      signal: ctrl.signal,
    });
  } catch (error) {
    if (ctrl.signal.aborted) {
      throw new Error(
        `Request timed out after ${Math.round(ms / 1000)} seconds.`,
      );
    }

    const originalMessage =
      error instanceof Error ? error.message : String(error);

    console.warn(`[NETWORK] Request failed: ${url}`, originalMessage);

    throw new Error(
      `Network request failed: ${url}. Is FastAPI running, and did you run: adb reverse tcp:8000 tcp:8000 ? (${originalMessage})`,
    );
  } finally {
    clearTimeout(timer);
  }
}

// Quiet reachability check (no error logs) used for the red banner
async function checkServer(): Promise<boolean> {
  if (USE_MOCK) {
    return true;
  }

  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 5000);

  try {
    const response = await fetch(`${API_URL}/health`, {
      headers: EXTRA_HEADERS,
      signal: ctrl.signal,
    });
    return response.ok;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

const delay = (ms: number) =>
  new Promise<void>(resolve => setTimeout(resolve, ms));

const absUrl = (path?: string) =>
  path
    ? path.startsWith('http')
      ? path
      : `${API_URL}${path}`
    : undefined;

/**
 * The Android picker can return content:// URIs.
 * Keep a local copy when possible, then upload that URI.
 * If copying fails, fall back to the original picker URI.
 */
async function getUploadUri(file: SelectedFile): Promise<string> {
  if (file.fileCopyUri?.startsWith('file://')) {
    return file.fileCopyUri;
  }

  try {
    const copies = await keepLocalCopy({
      files: [
        {
          uri: file.uri,
          fileName: file.name ?? `document-${Date.now()}`,
        },
      ],
      destination: 'cachesDirectory',
    });

    const copy = copies[0];

    if (copy?.status === 'success' && copy.localUri) {
      console.log('[PICKER] Local copy ready:', copy.localUri);
      return copy.localUri;
    }

    if (copy?.status === 'error') {
      console.warn('[PICKER] Local copy failed:', copy.copyError);
    }
  } catch (error) {
    console.warn('[PICKER] keepLocalCopy failed:', error);
  }

  console.log('[PICKER] Using original URI:', file.uri);
  return file.uri;
}

async function uploadDocument(file: {
  uri: string;
  name: string | null;
  type: string | null;
}): Promise<Doc> {
  const name = file.name ?? `document-${Date.now()}`;
  const startedAt = Date.now();

  if (USE_MOCK) {
    await delay(300);
    return {id: `mock-${Date.now()}`, name};
  }

  const form = new FormData();

  form.append(
    'files',
    {
      uri: file.uri,
      name,
      type: file.type ?? 'application/octet-stream',
    } as unknown as Blob,
  );

  console.log(`[UPLOAD] Starting: ${name}`);
  console.log(`[UPLOAD] URI: ${file.uri}`);
  console.log(`[UPLOAD] API: ${API_URL}/documents/upload`);

  try {
    // Do not manually set Content-Type here.
    // React Native must generate the multipart boundary.
    const response = await fetchTimeout(
      `${API_URL}/documents/upload`,
      {
        method: 'POST',
        body: form,
      },
      UPLOAD_TIMEOUT_MS,
    );

    const responseText = await response.text();
    const elapsed = ((Date.now() - startedAt) / 1000).toFixed(1);

    console.log(
      `[UPLOAD] HTTP ${response.status}; elapsed=${elapsed}s; file=${name}`,
    );

    if (!response.ok) {
      console.warn('[UPLOAD] Backend response:', responseText);

      throw new Error(
        `Upload failed (${response.status}): ${
          responseText || 'Backend returned an empty response.'
        }`,
      );
    }

    let data: any;

    try {
      data = JSON.parse(responseText);
    } catch {
      throw new Error(
        `Backend returned invalid JSON. Response: ${responseText.slice(
          0,
          300,
        )}`,
      );
    }

    const result = data.results?.[0];

    if (!result?.success || !result?.document_id) {
      throw new Error(
        result?.detail ??
          result?.error ??
          'Upload response did not contain a successful document ID.',
      );
    }

    console.log(`[UPLOAD] Completed: ${name} in ${elapsed}s`);

    return {
      id: String(result.document_id),
      name: result.filename ?? name,
      at: new Date().toISOString(),
    };
  } catch (error) {
    const elapsed = ((Date.now() - startedAt) / 1000).toFixed(1);
    const message =
      error instanceof Error ? error.message : String(error);

    console.warn(`[UPLOAD] Failed after ${elapsed}s: ${name}`, message);

    throw new Error(message);
  }
}

async function deleteDocument(doc: Doc): Promise<void> {
  if (USE_MOCK) {
    await delay(300);
    return;
  }

  const response = await fetchTimeout(
    `${API_URL}/documents/${encodeURIComponent(doc.id)}`,
    {method: 'DELETE'},
    20000,
  );

  if (!response.ok && response.status !== 404) {
    const body = await response.text();
    throw new Error(`Delete failed (${response.status}): ${body}`);
  }
}

async function fetchServerDocs(): Promise<Doc[] | null> {
  if (USE_MOCK) {
    return null;
  }

  try {
    const response = await fetchTimeout(
      `${API_URL}/documents`,
      {method: 'GET'},
      15000,
    );

    if (!response.ok) {
      console.log('[DOCS] Request failed:', response.status);
      return null;
    }

    const data = await response.json();

    const documents: Doc[] = (data.documents ?? []).map(
      (doc: {
        document_id: string;
        filename: string;
        uploaded_at?: string;
      }) => ({
        id: doc.document_id,
        name: doc.filename,
        at: doc.uploaded_at,
      }),
    );

    return documents.sort((a, b) =>
      String(b.at ?? '').localeCompare(String(a.at ?? '')),
    );
  } catch (error) {
    console.log('[DOCS] Could not load documents:', error);
    return null;
  }
}

async function askDocument(
  doc: Doc | null,
  question: string,
  lang: Lang,
): Promise<Reply> {
  if (USE_MOCK) {
    await delay(500);
    return {answer: 'Demo answer. Mock mode is enabled.'};
  }

  if (!doc) {
    throw new Error('No document selected');
  }

  const response = await fetchTimeout(
    `${API_URL}/ask`,
    {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        question,
        document_id: doc.id,
        language: lang,
      }),
    },
    120000,
  );

  if (!response.ok) {
    const body = await response.text();
    throw new Error(`Question request failed (${response.status}): ${body}`);
  }

  const data = await response.json();

  return {
    answer: data.answer,
    audioUrl: absUrl(data.audio_url),
  };
}

async function voiceAsk(
  doc: Doc | null,
  uri: string,
): Promise<Reply & {transcript: string}> {
  if (USE_MOCK) {
    await delay(500);
    return {
      transcript: '(voice)',
      answer: 'Demo voice answer.',
    };
  }

  if (!doc) {
    throw new Error('No document selected');
  }

  const form = new FormData();

  form.append(
    'file',
    {
      uri,
      name: 'voice.m4a',
      type: 'audio/m4a',
    } as unknown as Blob,
  );

  // No `language` is sent: the spoken language decides the reply language.
  const response = await fetchTimeout(
    `${API_URL}/voice-ask?document_id=${encodeURIComponent(
      doc.id,
    )}&top_k=3`,
    {
      method: 'POST',
      body: form,
    },
    180000,
  );

  const responseText = await response.text();
  let data: any;

  try {
    data = JSON.parse(responseText);
  } catch {
    throw new Error('Backend returned an invalid voice response.');
  }

  if (!response.ok) {
    throw new Error(
      String(data.detail ?? `Voice request failed (${response.status})`),
    );
  }

  return {
    transcript: data.transcript,
    answer: data.answer,
    audioUrl: absUrl(data.audio_url),
  };
}

// Asks for the microphone safely. On Android the request fails with
// "not attached to an Activity" if the screen is not fully active yet,
// so we check first, wait until the app is active, and retry a few times.
async function ensureMicPermission(): Promise<boolean> {
  if (Platform.OS !== 'android') {
    return true;
  }

  const permission = PermissionsAndroid.PERMISSIONS.RECORD_AUDIO;

  for (let attempt = 1; attempt <= 3; attempt += 1) {
    try {
      if (await PermissionsAndroid.check(permission)) {
        return true;
      }

      if (AppState.currentState !== 'active') {
        await delay(400);
        continue;
      }

      const result = await PermissionsAndroid.request(permission);
      return result === PermissionsAndroid.RESULTS.GRANTED;
    } catch (error) {
      console.warn(`[MIC] Permission attempt ${attempt} failed:`, error);
      await delay(500);
    }
  }

  return false;
}

function ServerBanner({
  t,
  rtl,
  onRetry,
}: {
  t: (typeof T)['en'];
  rtl: boolean;
  onRetry: () => void;
}) {
  return (
    <View style={styles.banner}>
      <Text style={[styles.bannerText, rtl && styles.rtl]}>
        {t.serverDown(API_URL)}
      </Text>
      <Pressable onPress={onRetry} hitSlop={8}>
        <Text style={styles.bannerBtn}>{t.retry}</Text>
      </Pressable>
    </View>
  );
}

function Waveform({active}: {active: boolean}) {
  const bars = useRef(
    [0, 1, 2, 3, 4].map(() => new Animated.Value(0.3)),
  ).current;

  useEffect(() => {
    if (!active) {
      bars.forEach(value => value.setValue(0.3));
      return;
    }

    const loops = bars.map((value, index) =>
      Animated.loop(
        Animated.sequence([
          Animated.timing(value, {
            toValue: 1,
            duration: 380 + index * 70,
            easing: Easing.inOut(Easing.quad),
            useNativeDriver: true,
          }),
          Animated.timing(value, {
            toValue: 0.25,
            duration: 380 + index * 70,
            easing: Easing.inOut(Easing.quad),
            useNativeDriver: true,
          }),
        ]),
      ),
    );

    loops.forEach(loop => loop.start());

    return () => loops.forEach(loop => loop.stop());
  }, [active, bars]);

  return (
    <View style={styles.wave}>
      {bars.map((value, index) => (
        <Animated.View
          key={index}
          style={[styles.waveBar, {transform: [{scaleY: value}]}]}
        />
      ))}
    </View>
  );
}

function VoiceOrb({
  listening,
  onPress,
}: {
  listening: boolean;
  onPress: () => void;
}) {
  const pulse = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    const loop = Animated.loop(
      Animated.timing(pulse, {
        toValue: 1,
        duration: listening ? 1100 : 2600,
        easing: Easing.out(Easing.quad),
        useNativeDriver: true,
      }),
    );

    pulse.setValue(0);
    loop.start();

    return () => loop.stop();
  }, [listening, pulse]);

  const ringStyle = (delayValue: number) => ({
    opacity: pulse.interpolate({
      inputRange: [0, 1],
      outputRange: [0.35 - delayValue * 0.15, 0],
    }),
    transform: [
      {
        scale: pulse.interpolate({
          inputRange: [0, 1],
          outputRange: [1, 1.9 + delayValue * 0.4],
        }),
      },
    ],
  });

  return (
    <Pressable onPress={onPress} accessibilityLabel="Voice input">
      <View style={styles.orbWrap}>
        <Animated.View style={[styles.orbRing, ringStyle(0)]} />
        <Animated.View style={[styles.orbRing, ringStyle(1)]} />
        <View style={styles.orb}>
          <Text style={styles.orbGlyph}>{listening ? '■' : '🎙'}</Text>
        </View>
      </View>
    </Pressable>
  );
}

function TypingDots() {
  const opacity = useRef(new Animated.Value(0.3)).current;

  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(opacity, {
          toValue: 1,
          duration: 500,
          useNativeDriver: true,
        }),
        Animated.timing(opacity, {
          toValue: 0.3,
          duration: 500,
          useNativeDriver: true,
        }),
      ]),
    );

    loop.start();

    return () => loop.stop();
  }, [opacity]);

  return (
    <Animated.View style={[styles.typing, {opacity}]}>
      <View style={styles.dot} />
      <View style={styles.dot} />
      <View style={styles.dot} />
    </Animated.View>
  );
}

function LanguageScreen({onPick}: {onPick: (lang: Lang) => void}) {
  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar barStyle="light-content" />

      <View style={styles.pickWrap}>
        <View style={styles.logoBig}>
          <Text style={styles.logoBigText}>آ</Text>
        </View>

        <Text style={styles.pickTitle}>اپنی زبان منتخب کریں</Text>
        <Text style={styles.pickSub}>Choose your language</Text>

        <View style={styles.pickList}>
          {(['ur', 'en'] as Lang[]).map(selectedLang => (
            <Pressable
              key={selectedLang}
              style={({pressed}) => [
                styles.langCard,
                pressed && styles.promptCardPressed,
              ]}
              onPress={() => onPick(selectedLang)}>
              <Text style={styles.langName}>{T[selectedLang].name}</Text>
              <Text style={styles.langHint}>{T[selectedLang].pickHint}</Text>
            </Pressable>
          ))}
        </View>
      </View>
    </SafeAreaView>
  );
}

function DocScreen({
  t,
  rtl,
  busy,
  progress,
  error,
  serverDown,
  onRetry,
  onPick,
  onSkip,
}: {
  t: (typeof T)['en'];
  rtl: boolean;
  busy: boolean;
  progress: string;
  error: string | null;
  serverDown: boolean;
  onRetry: () => void;
  onPick: () => void;
  onSkip: () => void;
}) {
  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar barStyle="light-content" />

      {serverDown && <ServerBanner t={t} rtl={rtl} onRetry={onRetry} />}

      <View style={styles.pickWrap}>
        <View style={styles.docDrop}>
          <Text style={styles.docDropIcon}>📄</Text>
        </View>

        <Text style={styles.pickTitle}>{t.docTitle}</Text>

        <Text style={[styles.docSubText, rtl && styles.greetingSubUr]}>
          {t.docSub}
        </Text>

        {busy ? (
          <View style={styles.busyRow}>
            <ActivityIndicator color={C.accent} />
            <Text style={styles.busyText}>{progress || t.uploading}</Text>
          </View>
        ) : (
          <Pressable style={styles.primaryBtn} onPress={onPick}>
            <Text style={styles.primaryBtnText}>{t.pick}</Text>
          </Pressable>
        )}

        {error && <Text style={styles.errorText}>{error}</Text>}

        {!busy && (
          <Pressable onPress={onSkip} style={styles.skipBtn}>
            <Text style={styles.skipText}>{t.skip}</Text>
          </Pressable>
        )}
      </View>
    </SafeAreaView>
  );
}

function AppContent() {
  const [lang, setLang] = useState<Lang | null>(null);
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<Message[]>([]);
  const [listening, setListening] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [docs, setDocs] = useState<Doc[]>([]);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [skipped, setSkipped] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = useState('');
  const [ready, setReady] = useState(false);
  const [playingUrl, setPlayingUrl] = useState<string | null>(null);
  const [serverDown, setServerDown] = useState(false);

  const scrollRef = useRef<any>(null);
  const uploadLock = useRef(false);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;

    Sound.addPlaybackEndListener(() => {
      if (mountedRef.current) {
        setPlayingUrl(null);
      }
    });

    return () => {
      mountedRef.current = false;
      Sound.removePlaybackEndListener();
      Sound.stopPlayer().catch(() => {});
      Sound.stopRecorder().catch(() => {});
    };
  }, []);

  const refreshDocs = async () => {
    const list = await fetchServerDocs();

    if (list && mountedRef.current) {
      setDocs(list);

      setActiveId(currentId => {
        if (currentId && list.some(doc => doc.id === currentId)) {
          return currentId;
        }

        return list[0]?.id ?? null;
      });
    }
  };

  // Checks the server, shows/hides the red banner, reloads documents
  const retryServer = async () => {
    const ok = await checkServer();

    if (mountedRef.current) {
      setServerDown(!ok);
    }

    if (ok) {
      await refreshDocs();
    }
  };

  useEffect(() => {
    let mounted = true;

    (async () => {
      try {
        const raw = await AsyncStorage.getItem(STORE_KEY);

        if (raw && mounted) {
          const data = JSON.parse(raw);

          if (data.lang) {
            setLang(data.lang);
          }

          setActiveId(data.activeId ?? null);
        }
      } catch (error) {
        console.log('[STORAGE] Could not restore preferences:', error);
      }

      if (mounted) {
        await retryServer();

        if (mounted) {
          setReady(true);
        }
      }
    })();

    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    if (!ready) {
      return;
    }

    const subscription = AppState.addEventListener('change', state => {
      if (state === 'active') {
        retryServer();
      }
    });

    return () => subscription.remove();
  }, [ready]);

  useEffect(() => {
    if (!ready) {
      return;
    }

    AsyncStorage.setItem(
      STORE_KEY,
      JSON.stringify({lang, activeId}),
    ).catch(error => console.log('[STORAGE] Save failed:', error));
  }, [ready, lang, activeId]);

  const t = T[lang ?? 'en'];
  const rtl = lang === 'ur';
  const flip = rtl && styles.rowReverse;
  const align = rtl && styles.rtl;

  const activeDoc = docs.find(doc => doc.id === activeId) ?? docs[0] ?? null;

  const timeNow = () =>
    new Date().toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
    });

  const pickDocuments = async () => {
    if (uploadLock.current) {
      console.log('[PICKER] Ignored: another picker/upload is active.');
      return;
    }

    uploadLock.current = true;
    setUploadError(null);
    setUploadProgress('');

    try {
      // Avoid presenting the native picker during the current press transition.
      await delay(500);

      const appState = AppState.currentState;

      if (appState === 'background' || appState === 'inactive') {
        throw new Error(
          'Awaaz AI is not active. Return to the app and try selecting the file again.',
        );
      }

      console.log('[PICKER] Opening native document picker.');

      const selectedFiles = (await pick({
        type: [types.pdf, types.plainText, types.docx],
        allowMultiSelection: true,
      })) as SelectedFile[];

      if (!selectedFiles?.length) {
        console.log('[PICKER] No files selected.');
        return;
      }

      // The limit is per upload batch (the backend accepts 3 at a time).
      const files = selectedFiles.slice(0, MAX_DOCS);

      if (selectedFiles.length > MAX_DOCS) {
        Alert.alert(
          'Document limit',
          `You can upload ${MAX_DOCS} documents at a time. Extra selections were ignored.`,
        );
      }

      console.log(`[PICKER] Selected ${files.length} file(s).`);

      setUploading(true);

      const failedNames: string[] = [];
      let completed = 0;

      for (
        let start = 0;
        start < files.length;
        start += UPLOAD_CONCURRENCY
      ) {
        const batch = files.slice(start, start + UPLOAD_CONCURRENCY);

        setUploadProgress(
          `Uploading ${Math.min(start + batch.length, files.length)} of ${files.length}…`,
        );

        const outcomes = await Promise.all(
          batch.map(async (file, batchIndex) => {
            const index = start + batchIndex;
            const fileName = file.name ?? `document-${index + 1}`;

            try {
              console.log(
                `[UPLOAD QUEUE] Preparing ${index + 1}/${files.length}: ${fileName}`,
              );

              const uri = await getUploadUri(file);

              const doc = await uploadDocument({
                uri,
                name: file.name,
                type: file.type,
              });

              return {
                doc,
                fileName,
                error: null as string | null,
              };
            } catch (error) {
              const message =
                error instanceof Error ? error.message : String(error);

              console.warn(
                `[UPLOAD QUEUE] Failed: ${fileName}: ${message}`,
              );

              return {
                doc: null,
                fileName,
                error: message,
              };
            }
          }),
        );

        for (const outcome of outcomes) {
          completed += 1;

          if (outcome.doc) {
            const uploadedDoc = outcome.doc;

            setDocs(previous => {
              if (previous.some(old => old.id === uploadedDoc.id)) {
                return previous;
              }

              return [...previous, uploadedDoc];
            });

            setActiveId(uploadedDoc.id);
            setSkipped(false);
          } else {
            failedNames.push(
              `${outcome.fileName}: ${outcome.error ?? 'Unknown error'}`,
            );
          }

          setUploadProgress(`Processed ${completed} of ${files.length}…`);
        }
      }

      if (failedNames.length > 0) {
        const summary = failedNames.join('\n');
        setUploadError(summary);

        Alert.alert(
          'Upload result',
          `${files.length - failedNames.length} file(s) uploaded successfully.\n\n${summary}`,
        );
      } else {
        setUploadError(null);
      }

      // Refresh after the attempts: the server may have saved a file even if
      // the app lost the response during a network interruption.
      await refreshDocs();
    } catch (error) {
      if (
        isErrorWithCode(error) &&
        error.code === errorCodes.OPERATION_CANCELED
      ) {
        console.log('[PICKER] User cancelled selection.');
        return;
      }

      console.warn('[PICKER] Error:', error);

      const message =
        error instanceof Error ? error.message : String(error);

      setUploadError(message || t.uploadFail);

      Alert.alert(
        'Document picker / upload error',
        message || t.uploadFail,
      );
    } finally {
      uploadLock.current = false;

      if (mountedRef.current) {
        setUploading(false);
        setUploadProgress('');
      }
    }
  };

  const confirmDelete = (doc: Doc) => {
    Alert.alert(t.deleteTitle, t.deleteMsg(doc.name), [
      {text: t.cancel, style: 'cancel'},
      {
        text: t.delete,
        style: 'destructive',
        onPress: async () => {
          setDeletingId(doc.id);

          try {
            await deleteDocument(doc);

            const remaining = docs.filter(item => item.id !== doc.id);
            setDocs(remaining);

            if (activeId === doc.id) {
              setActiveId(remaining[0]?.id ?? null);
            }

            if (remaining.length === 0) {
              setMessages([]);
              setSkipped(false);
            }
          } catch (error) {
            console.warn('[DELETE] Error:', error);

            Alert.alert(
              t.deleteFail,
              error instanceof Error ? error.message : String(error),
            );
          } finally {
            setDeletingId(null);
          }
        },
      },
    ]);
  };

  const addReply = (text: string, audioUrl?: string) => {
    setMessages(previous => [
      ...previous,
      {
        id: `${Date.now()}-r`,
        sender: 'assistant',
        text: cleanText(text),
        audioUrl,
        time: timeNow(),
      },
    ]);
  };

  const newChat = () => {
    setMessages([]);
    setInput('');
  };

  const sendMessage = (text = input) => {
    const clean = text.trim();

    if (!clean || thinking) {
      return;
    }

    setMessages(previous => [
      ...previous,
      {
        id: `${Date.now()}-u`,
        text: clean,
        sender: 'user',
        time: timeNow(),
      },
    ]);

    setInput('');

    if (!activeDoc && !USE_MOCK) {
      addReply(t.needDoc);
      return;
    }

    setThinking(true);

    // Typed question -> text answer only (no automatic voice).
    askDocument(activeDoc, clean, lang ?? 'en')
      .then(reply => addReply(reply.answer, reply.audioUrl))
      .catch(error => {
        console.warn('[ASK] Error:', error);
        addReply(error instanceof Error ? error.message : t.failReply);
      })
      .finally(() => setThinking(false));
  };

  const playAudio = async (url: string) => {
    try {
      await Sound.stopPlayer();
    } catch {}

    if (playingUrl === url) {
      setPlayingUrl(null);
      return;
    }

    try {
      setPlayingUrl(url);
      console.log('[AUDIO] Playing:', url);
      await Sound.startPlayer(url, EXTRA_HEADERS);
    } catch (error) {
      setPlayingUrl(null);

      const message = error instanceof Error ? error.message : String(error);

      console.warn('[AUDIO] Playback error:', message);
      Alert.alert('Audio error', `${message}\n\n${url}`);
    }
  };

  const startVoice = async () => {
    if (thinking) {
      return;
    }

    if (!activeDoc && !USE_MOCK) {
      addReply(t.needDoc);
      return;
    }

    if (!(await ensureMicPermission())) {
      addReply(t.micDenied);
      return;
    }

    try {
      await Sound.stopPlayer();
    } catch {}

    setPlayingUrl(null);

    try {
      await Sound.startRecorder();
      setListening(true);
    } catch (error) {
      console.warn('[VOICE] Start recording error:', error);
      addReply(t.failReply);
    }
  };

  const stopRecording = async (): Promise<string | null> => {
    setListening(false);

    try {
      return await Sound.stopRecorder();
    } catch (error) {
      console.warn('[VOICE] Stop recording error:', error);
      return null;
    }
  };

  // Top "Cancel": stop and throw the recording away
  const cancelVoice = async () => {
    await stopRecording();
  };

  // Bottom ■: stop and send. Voice question -> voice answer plays by itself.
  const sendVoice = async () => {
    const uri = await stopRecording();

    if (!uri || thinking) {
      return;
    }

    setThinking(true);

    try {
      const reply = await voiceAsk(activeDoc, uri);

      setMessages(previous => [
        ...previous,
        {
          id: `${Date.now()}-u`,
          text: `🎤 ${reply.transcript}`,
          sender: 'user',
          time: timeNow(),
        },
      ]);

      addReply(reply.answer, reply.audioUrl);

      if (reply.audioUrl) {
        playAudio(reply.audioUrl);
      }
    } catch (error) {
      console.warn('[VOICE] Request error:', error);

      const message =
        error instanceof Error ? error.message : String(error);

      addReply(message.includes('No speech') ? t.noSpeech : message);
    } finally {
      setThinking(false);
    }
  };

  const toggleVoice = () => {
    (listening ? sendVoice() : startVoice()).catch(error =>
      console.warn('[VOICE] Unexpected error:', error),
    );
  };

  if (!ready) {
    return (
      <SafeAreaView style={[styles.safe, styles.center]}>
        <ActivityIndicator color={C.accent} />
      </SafeAreaView>
    );
  }

  if (!lang) {
    return <LanguageScreen onPick={setLang} />;
  }

  if (docs.length === 0 && !skipped) {
    return (
      <DocScreen
        t={t}
        rtl={rtl}
        busy={uploading}
        progress={uploadProgress}
        error={uploadError}
        serverDown={serverDown}
        onRetry={retryServer}
        onPick={pickDocuments}
        onSkip={() => setSkipped(true)}
      />
    );
  }

  const empty = messages.length === 0;
  const canSend = input.trim().length > 0;

  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar barStyle="light-content" />

      <KeyboardAvoidingView style={styles.flex} behavior="padding">
        <View style={[styles.header, flip]}>
          <View style={[styles.brand, flip]}>
            <View style={styles.logo}>
              <Text style={styles.logoText}>آ</Text>
            </View>

            <View style={{alignItems: rtl ? 'flex-end' : 'flex-start'}}>
              <Text style={styles.brandName}>{t.brand}</Text>

              <View style={[styles.status, flip]}>
                <View
                  style={[
                    styles.statusDot,
                    serverDown && styles.statusDotDown,
                  ]}
                />
                <Text style={styles.statusText}>{t.status}</Text>
              </View>
            </View>
          </View>

          <View style={[styles.actions, flip]}>
            {!empty && (
              <Pressable style={styles.ghostBtn} onPress={newChat}>
                <Text style={styles.ghostBtnText}>{t.newChat}</Text>
              </Pressable>
            )}

            <Pressable
              style={styles.ghostBtn}
              onPress={() => setLang(rtl ? 'en' : 'ur')}>
              <Text style={styles.ghostBtnText}>{t.switchTo}</Text>
            </Pressable>
          </View>
        </View>

        {serverDown && <ServerBanner t={t} rtl={rtl} onRetry={retryServer} />}

        {(docs.length > 0 || uploading || skipped) && (
          <View style={styles.docList}>
            <ScrollView
              style={styles.docScroll}
              contentContainerStyle={styles.docListInner}
              nestedScrollEnabled>
              {docs.map(doc => (
                <Pressable
                  key={doc.id}
                  style={[
                    styles.docChip,
                    flip,
                    docs.length > 1 &&
                      doc.id === activeDoc?.id &&
                      styles.docChipActive,
                  ]}
                  onPress={() => setActiveId(doc.id)}>
                  <Text style={styles.docChipIcon}>📄</Text>

                  <Text style={[styles.docName, align]} numberOfLines={1}>
                    {doc.name}
                  </Text>

                  {deletingId === doc.id ? (
                    <ActivityIndicator size="small" color={C.accent} />
                  ) : (
                    <Pressable
                      hitSlop={10}
                      accessibilityLabel={t.delete}
                      onPress={() => confirmDelete(doc)}>
                      <Text style={styles.docDelete}>✕</Text>
                    </Pressable>
                  )}
                </Pressable>
              ))}
            </ScrollView>

            {uploading ? (
              <View style={[styles.docChip, flip]}>
                <ActivityIndicator size="small" color={C.accent} />
                <Text style={[styles.docName, align]}>
                  {uploadProgress || t.uploading}
                </Text>
              </View>
            ) : (
              <View style={[styles.addRow, flip]}>
                <Pressable
                  style={[styles.addChip, styles.addChipFlex]}
                  onPress={pickDocuments}>
                  <Text style={styles.addChipText}>+ {t.addDoc}</Text>
                </Pressable>

                <Pressable
                  style={styles.refreshBtn}
                  accessibilityLabel="Refresh"
                  onPress={retryServer}>
                  <Text style={styles.refreshText}>↻</Text>
                </Pressable>
              </View>
            )}

            {docs.length > 1 && (
              <Text style={[styles.hintText, align]}>{t.selectHint}</Text>
            )}

            {uploadError && (
              <Text style={styles.errorText}>{uploadError}</Text>
            )}
          </View>
        )}

        <ScrollView
          ref={scrollRef}
          style={styles.flex}
          contentContainerStyle={[
            styles.content,
            empty && styles.contentEmpty,
          ]}
          keyboardShouldPersistTaps="handled"
          onContentSizeChange={() =>
            scrollRef.current?.scrollToEnd({animated: true})
          }>
          {empty ? (
            <View style={styles.hero}>
              <VoiceOrb listening={listening} onPress={toggleVoice} />

              <Text style={styles.greeting}>{t.greeting}</Text>

              <Text style={[styles.greetingSub, rtl && styles.greetingSubUr]}>
                {docs.length > 0 ? t.docReady : t.sub}
              </Text>

              <View style={styles.promptList}>
                {t.prompts.map(prompt => (
                  <Pressable
                    key={prompt}
                    style={({pressed}) => [
                      styles.promptCard,
                      pressed && styles.promptCardPressed,
                    ]}
                    onPress={() => sendMessage(prompt)}>
                    <Text
                      style={[
                        styles.promptTitle,
                        (rtl || isUrdu(prompt)) && styles.rtl,
                        rtl && styles.msgUrdu,
                      ]}>
                      {prompt}
                    </Text>
                  </Pressable>
                ))}
              </View>
            </View>
          ) : (
            <>
              {messages.map(message => {
                const user = message.sender === 'user';

                return (
                  <View
                    key={message.id}
                    style={[
                      styles.row,
                      {
                        alignItems: user !== rtl ? 'flex-end' : 'flex-start',
                      },
                    ]}>
                    <View
                      style={[
                        styles.bubble,
                        user ? styles.bubbleUser : styles.bubbleAi,
                      ]}>
                      <Text
                        style={[
                          styles.msg,
                          isUrdu(message.text) && styles.rtl,
                          isUrdu(message.text) && styles.msgUrdu,
                        ]}>
                        {message.text}
                      </Text>

                      {!user && message.audioUrl && (
                        <Pressable
                          style={styles.speakBtn}
                          onPress={() =>
                            playAudio(message.audioUrl as string)
                          }>
                          <Text style={styles.speakText}>
                            {playingUrl === message.audioUrl ? '⏹' : '🔊'}
                          </Text>
                        </Pressable>
                      )}
                    </View>

                    <Text style={styles.time}>{message.time}</Text>
                  </View>
                );
              })}

              {thinking && (
                <View
                  style={[
                    styles.row,
                    {alignItems: rtl ? 'flex-end' : 'flex-start'},
                  ]}>
                  <View style={[styles.bubble, styles.bubbleAi]}>
                    <TypingDots />
                  </View>
                </View>
              )}
            </>
          )}
        </ScrollView>

        <View style={styles.composerArea}>
          {listening && (
            <View style={[styles.listenBar, flip]}>
              <Waveform active={listening} />
              <Text style={[styles.listenText, align]}>{t.listening}</Text>

              <Pressable onPress={cancelVoice} hitSlop={10}>
                <Text style={styles.listenStop}>{t.cancel}</Text>
              </Pressable>
            </View>
          )}

          <View style={[styles.composer, flip, rtl && styles.composerRtl]}>
            <TextInput
              style={[styles.input, align]}
              placeholder={docs.length > 0 ? t.placeholderDoc : t.placeholder}
              placeholderTextColor={C.muted}
              value={input}
              onChangeText={setInput}
              multiline
              maxLength={2000}
            />

            {canSend ? (
              <Pressable
                style={styles.send}
                disabled={thinking}
                onPress={() => sendMessage()}>
                <Text style={styles.sendIcon}>↑</Text>
              </Pressable>
            ) : (
              <Pressable
                style={[styles.send, listening && styles.sendLive]}
                disabled={thinking}
                onPress={toggleVoice}>
                <Text style={styles.micIcon}>{listening ? '■' : '🎙'}</Text>
              </Pressable>
            )}
          </View>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <AppContent />
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  flex: {flex: 1},
  safe: {flex: 1, backgroundColor: C.bg},
  center: {alignItems: 'center', justifyContent: 'center'},

  header: {
    paddingHorizontal: 20,
    paddingVertical: 14,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: C.line,
  },
  brand: {flexDirection: 'row', alignItems: 'center', gap: 12},
  logo: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: C.accent,
    alignItems: 'center',
    justifyContent: 'center',
  },
  logoText: {color: C.accentInk, fontSize: 24, fontWeight: '800'},
  brandName: {color: C.text, fontSize: 18, fontWeight: '700'},
  status: {flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 2},
  statusDot: {width: 6, height: 6, borderRadius: 3, backgroundColor: C.ok},
  statusDotDown: {backgroundColor: '#E5624A'},
  statusText: {color: C.muted, fontSize: 12},
  ghostBtn: {
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 999,
    borderWidth: 1,
    borderColor: C.line,
  },
  ghostBtnText: {color: C.text, fontSize: 13, fontWeight: '600'},
  actions: {flexDirection: 'row', alignItems: 'center', gap: 8},
  rowReverse: {flexDirection: 'row-reverse'},

  banner: {
    marginHorizontal: 18,
    marginTop: 12,
    padding: 12,
    borderRadius: 12,
    backgroundColor: '#3A1F24',
    borderWidth: 1,
    borderColor: '#7A3340',
    gap: 8,
  },
  bannerText: {color: '#FFB4A8', fontSize: 13, lineHeight: 19},
  bannerBtn: {color: C.accent, fontSize: 13, fontWeight: '700'},

  content: {paddingHorizontal: 18, paddingTop: 20, paddingBottom: 12},
  contentEmpty: {flexGrow: 1, justifyContent: 'center'},
  hero: {alignItems: 'center'},
  orbWrap: {
    width: 120,
    height: 120,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 28,
  },
  orbRing: {
    position: 'absolute',
    width: 96,
    height: 96,
    borderRadius: 48,
    backgroundColor: C.accent,
  },
  orb: {
    width: 96,
    height: 96,
    borderRadius: 48,
    backgroundColor: C.accent,
    alignItems: 'center',
    justifyContent: 'center',
  },
  orbGlyph: {fontSize: 34, color: C.accentInk},
  greeting: {color: C.text, fontSize: 34, fontWeight: '700'},
  greetingSub: {
    color: C.muted,
    fontSize: 15,
    lineHeight: 23,
    textAlign: 'center',
    marginTop: 10,
    maxWidth: 300,
  },
  greetingSubUr: {fontSize: 17, lineHeight: 28},
  promptList: {alignSelf: 'stretch', gap: 10, marginTop: 34},
  promptCard: {
    backgroundColor: C.surface,
    borderRadius: 16,
    paddingHorizontal: 16,
    paddingVertical: 14,
    borderWidth: 1,
    borderColor: C.line,
  },
  promptCardPressed: {backgroundColor: C.surfaceHi},
  promptTitle: {color: C.text, fontSize: 15, fontWeight: '600'},

  row: {marginBottom: 14, alignItems: 'flex-start'},
  bubble: {
    maxWidth: '84%',
    paddingHorizontal: 15,
    paddingVertical: 11,
    borderRadius: 20,
  },
  bubbleAi: {
    backgroundColor: C.surface,
    borderBottomLeftRadius: 6,
    borderWidth: 1,
    borderColor: C.line,
  },
  bubbleUser: {backgroundColor: C.user, borderBottomRightRadius: 6},
  msg: {color: C.text, fontSize: 15, lineHeight: 22},
  msgUrdu: {fontSize: 17, lineHeight: 28},
  rtl: {writingDirection: 'rtl', textAlign: 'right'},
  time: {color: C.muted, fontSize: 11, marginTop: 5, marginHorizontal: 4},
  typing: {flexDirection: 'row', gap: 5, paddingVertical: 6},
  dot: {width: 7, height: 7, borderRadius: 4, backgroundColor: C.muted},

  composerArea: {
    paddingHorizontal: 14,
    paddingTop: 8,
    paddingBottom: 10,
    gap: 8,
  },
  listenBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    backgroundColor: C.surfaceHi,
    borderRadius: 16,
    paddingHorizontal: 14,
    paddingVertical: 10,
  },
  wave: {flexDirection: 'row', alignItems: 'center', gap: 3, height: 24},
  waveBar: {
    width: 3,
    height: 24,
    borderRadius: 2,
    backgroundColor: C.accent,
  },
  listenText: {flex: 1, color: C.text, fontSize: 14},
  listenStop: {color: C.accent, fontSize: 14, fontWeight: '700'},
  composer: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    backgroundColor: C.surface,
    borderRadius: 26,
    borderWidth: 1,
    borderColor: C.line,
    paddingLeft: 18,
    paddingRight: 6,
    paddingVertical: 6,
  },
  input: {
    flex: 1,
    color: C.text,
    fontSize: 16,
    maxHeight: 110,
    minHeight: 44,
    textAlignVertical: 'center',
    paddingTop: Platform.OS === 'ios' ? 10 : 6,
    paddingBottom: Platform.OS === 'ios' ? 10 : 6,
  },
  send: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: C.accent,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sendLive: {backgroundColor: '#E5624A'},
  sendIcon: {color: C.accentInk, fontSize: 24, fontWeight: '800'},
  micIcon: {fontSize: 19, color: C.accentInk},
  composerRtl: {paddingLeft: 6, paddingRight: 18},

  docChipActive: {borderColor: C.accent},
  hintText: {color: C.muted, fontSize: 12},
  docScroll: {maxHeight: 168},
  docListInner: {gap: 8},
  addRow: {flexDirection: 'row', alignItems: 'center', gap: 8},
  addChipFlex: {flex: 1},
  refreshBtn: {
    width: 40,
    height: 40,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: C.line,
    alignItems: 'center',
    justifyContent: 'center',
  },
  refreshText: {color: C.text, fontSize: 18},
  docList: {marginHorizontal: 18, marginTop: 12, gap: 8},
  docDelete: {color: C.muted, fontSize: 16, paddingHorizontal: 4},
  addChip: {
    alignItems: 'center',
    paddingVertical: 10,
    borderRadius: 14,
    borderWidth: 1,
    borderStyle: 'dashed',
    borderColor: C.accent,
  },
  addChipText: {color: C.accent, fontSize: 13, fontWeight: '700'},
  docChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingHorizontal: 14,
    paddingVertical: 10,
    backgroundColor: C.surface,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: C.line,
  },
  docName: {flex: 1, color: C.text, fontSize: 14, fontWeight: '600'},
  docChipIcon: {fontSize: 16},
  speakBtn: {alignSelf: 'flex-start', marginTop: 8, paddingVertical: 2},
  speakText: {fontSize: 16},

  docDrop: {
    width: 120,
    height: 120,
    borderRadius: 28,
    borderWidth: 2,
    borderStyle: 'dashed',
    borderColor: C.accent,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 28,
  },
  docDropIcon: {fontSize: 44},
  docSubText: {
    color: C.muted,
    fontSize: 15,
    lineHeight: 23,
    textAlign: 'center',
    marginTop: 10,
    maxWidth: 300,
  },
  primaryBtn: {
    marginTop: 32,
    backgroundColor: C.accent,
    borderRadius: 999,
    paddingHorizontal: 34,
    paddingVertical: 15,
  },
  primaryBtnText: {color: C.accentInk, fontSize: 16, fontWeight: '800'},
  busyRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    marginTop: 32,
  },
  busyText: {color: C.text, fontSize: 15},
  errorText: {
    color: '#FF8A7A',
    fontSize: 14,
    marginTop: 16,
    textAlign: 'center',
  },
  skipBtn: {marginTop: 22, padding: 8},
  skipText: {color: C.muted, fontSize: 14},

  pickWrap: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: 24,
  },
  logoBig: {
    width: 84,
    height: 84,
    borderRadius: 42,
    backgroundColor: C.accent,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 28,
  },
  logoBigText: {color: C.accentInk, fontSize: 48, fontWeight: '800'},
  pickTitle: {color: C.text, fontSize: 28, fontWeight: '700'},
  pickSub: {color: C.muted, fontSize: 15, marginTop: 8},
  pickList: {alignSelf: 'stretch', gap: 12, marginTop: 36},
  langCard: {
    backgroundColor: C.surface,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: C.line,
    paddingVertical: 20,
    alignItems: 'center',
  },
  langName: {color: C.text, fontSize: 24, fontWeight: '700'},
  langHint: {color: C.muted, fontSize: 14, marginTop: 6},
});