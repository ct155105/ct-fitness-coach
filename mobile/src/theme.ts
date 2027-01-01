import { useColorScheme } from '@/components/useColorScheme';

export interface AppTheme {
  bg: string;
  surface: string;
  surfaceAlt: string;
  border: string;
  text: string;
  muted: string;
  accent: string;
  accentSoft: string;
  accentInk: string;
  blue: string;
  blueSoft: string;
  amber: string;
  danger: string;
  ringTrack: string;
}

export const LIGHT_THEME: AppTheme = {
  bg: '#f6f7f9',
  surface: '#ffffff',
  surfaceAlt: '#eef1f5',
  border: '#e2e6ed',
  text: '#111827',
  muted: '#5b6577',
  accent: '#10b981',
  accentSoft: '#d1fae5',
  accentInk: '#065f46',
  blue: '#2563eb',
  blueSoft: '#dbeafe',
  amber: '#d97706',
  danger: '#e11d48',
  ringTrack: '#e5e7eb',
};

export const DARK_THEME: AppTheme = {
  bg: '#0c0f14',
  surface: '#151a22',
  surfaceAlt: '#1e2531',
  border: '#283142',
  text: '#f3f6fb',
  muted: '#94a3b8',
  accent: '#34d399',
  accentSoft: '#064e3b',
  accentInk: '#a7f3d0',
  blue: '#60a5fa',
  blueSoft: '#1e3a5f',
  amber: '#fbbf24',
  danger: '#fb7185',
  ringTrack: '#263042',
};

export function useAppTheme(): AppTheme {
  const scheme = useColorScheme();
  return scheme === 'dark' ? DARK_THEME : LIGHT_THEME;
}
