"""Turns text meant for Kodi's renderer into text meant for speech."""
import re

_BREAK = re.compile(r'\[CR\]', re.I)
_TAG = re.compile(r'\[/?(?:B|I|LIGHT|UPPERCASE|LOWERCASE|CAPITALIZE|TABS|COLOR)(?:[ =][^\[\]]*)?\]', re.I)
_UNRESOLVED = re.compile(r'\$[A-Z]+\[[^\[\]]*\]')  # skin mistakes such as '$PARAM[header_label]'
_SPACE = re.compile(r'[ \t\r\f\v\u00a0]+')
_NEWLINES = re.compile(r'\s*\n\s*')


def clean(text):
    """Strip formatting tags and useless whitespace. Safe on None."""
    if not text:
        return ''
    text = _UNRESOLVED.sub('', _TAG.sub('', _BREAK.sub('\n', text)))
    # Private-use characters are icon-font glyphs; the rest is invisible.
    text = ''.join(c for c in text if not '\ue000' <= c <= '\uf8ff' and c not in '\u200b\u200e\u200f\ufeff\x00')
    text = _NEWLINES.sub('\n', _SPACE.sub(' ', text)).strip()
    return text if any(c.isalnum() for c in text) or len(text) <= 3 else ''


def unique(texts):
    """Clean every text, dropping empty ones and repetitions, in order."""
    seen, result = set(), []
    for text in texts:
        text = clean(text)
        if text and text.lower() not in seen:
            seen.add(text.lower())
            result.append(text)
    return result
