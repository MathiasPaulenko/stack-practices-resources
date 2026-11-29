/**
 * DOMPurify-based sanitization for user-submitted HTML and Markdown.
 *
 * Run: npm install dompurify marked && npx ts-node sanitize.ts
 */

import DOMPurify from 'dompurify';
import { marked } from 'marked';

// Allowlist config: links + formatting, no iframes/scripts/event handlers.
const config = {
  ALLOWED_TAGS: [
    'p', 'br', 'strong', 'em', 'u', 'a', 'ul', 'ol', 'li',
    'blockquote', 'code', 'pre', 'h1', 'h2', 'h3',
  ],
  ALLOWED_ATTR: ['href', 'title', 'target', 'rel'],
  ALLOW_DATA_ATTR: false,
};

// Force rel="noopener noreferrer" on all links that survive sanitization.
DOMPurify.addHook('afterSanitizeAttributes', (node) => {
  if (node.tagName === 'A' && node.getAttribute('href')) {
    node.setAttribute('rel', 'noopener noreferrer');
    node.setAttribute('target', '_blank');
  }
});

export function sanitizeHtml(dirty: string): string {
  return DOMPurify.sanitize(dirty, config);
}

export function renderMarkdown(markdownText: string): string {
  // markdown -> HTML -> sanitize (marked's built-in sanitize is deprecated)
  const rawHtml = marked.parse(markdownText) as string;
  return DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: [
      'p', 'br', 'strong', 'em', 'code', 'pre', 'a',
      'ul', 'ol', 'li', 'blockquote', 'h1', 'h2', 'h3',
      'table', 'thead', 'tbody', 'tr', 'th', 'td',
    ],
    ALLOWED_ATTR: ['href', 'title', 'rel', 'target'],
  });
}
