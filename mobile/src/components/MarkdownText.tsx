import React from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { useAppTheme } from '@/src/theme';

interface MarkdownTextProps {
  content: string;
  color: string;
  isUser?: boolean;
}

/**
 * Lightweight, zero-dependency React Native Markdown renderer tuned for Coach replies.
 * Supports headings (#/##/###), bullet & numbered lists, **bold**, *italic*, and `inline code`.
 */
export function MarkdownText({
  content,
  color,
  isUser = false,
}: MarkdownTextProps) {
  const theme = useAppTheme();
  const codeBg = isUser ? 'rgba(255,255,255,0.2)' : theme.surfaceAlt;

  const renderInline = (line: string, keyPrefix: string) => {
    const tokenRegex = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
    const parts = line.split(tokenRegex);

    return parts.map((part, idx) => {
      const key = `${keyPrefix}_${idx}`;
      if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
        return (
          <Text key={key} style={styles.bold}>
            {part.slice(2, -2)}
          </Text>
        );
      }
      if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
        return (
          <Text key={key} style={styles.italic}>
            {part.slice(1, -1)}
          </Text>
        );
      }
      if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
        return (
          <Text
            key={key}
            style={[styles.inlineCode, { backgroundColor: codeBg }]}
          >
            {part.slice(1, -1)}
          </Text>
        );
      }
      return <React.Fragment key={key}>{part}</React.Fragment>;
    });
  };

  const lines = content.split('\n');

  return (
    <View style={styles.container}>
      {lines.map((rawLine, idx) => {
        const trimmed = rawLine.trim();
        if (!trimmed) {
          return <View key={`sp_${idx}`} style={styles.spacer} />;
        }

        // Headings (#, ##, ###)
        const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);
        if (headingMatch) {
          const level = headingMatch[1].length;
          const headingStyle =
            level === 1
              ? styles.h1
              : level === 2
                ? styles.h2
                : styles.h3;
          return (
            <Text key={`h_${idx}`} style={[headingStyle, { color }]}>
              {renderInline(headingMatch[2], `h_${idx}`)}
            </Text>
          );
        }

        // Bullet list (- or *)
        const bulletMatch = trimmed.match(/^[-*•]\s+(.+)$/);
        if (bulletMatch) {
          return (
            <View key={`b_${idx}`} style={styles.listRow}>
              <Text style={[styles.bullet, { color }]}>•</Text>
              <Text style={[styles.body, styles.listText, { color }]}>
                {renderInline(bulletMatch[1], `b_${idx}`)}
              </Text>
            </View>
          );
        }

        // Numbered list (1. )
        const numMatch = trimmed.match(/^(\d+\.)\s+(.+)$/);
        if (numMatch) {
          return (
            <View key={`n_${idx}`} style={styles.listRow}>
              <Text style={[styles.numLabel, { color }]}>{numMatch[1]}</Text>
              <Text style={[styles.body, styles.listText, { color }]}>
                {renderInline(numMatch[2], `n_${idx}`)}
              </Text>
            </View>
          );
        }

        return (
          <Text key={`p_${idx}`} style={[styles.body, { color }]}>
            {renderInline(trimmed, `p_${idx}`)}
          </Text>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { gap: 4 },
  spacer: { height: 4 },
  body: { fontSize: 14, lineHeight: 20 },
  h1: { fontSize: 17, fontWeight: '800', lineHeight: 23, marginTop: 4 },
  h2: { fontSize: 15, fontWeight: '800', lineHeight: 21, marginTop: 3 },
  h3: { fontSize: 14, fontWeight: '700', lineHeight: 20, marginTop: 2 },
  bold: { fontWeight: '700' },
  italic: { fontStyle: 'italic' },
  inlineCode: {
    fontFamily: 'SpaceMono',
    fontSize: 12,
    borderRadius: 4,
    paddingHorizontal: 4,
  },
  listRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 6,
    paddingLeft: 4,
  },
  bullet: { fontSize: 14, lineHeight: 20, fontWeight: '700' },
  numLabel: { fontSize: 13, lineHeight: 20, fontWeight: '700', minWidth: 18 },
  listText: { flex: 1 },
});
