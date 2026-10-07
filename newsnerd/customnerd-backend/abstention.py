"""Citation invariant for explicit whole-answer abstention. Used only behind NEWSNERD_AGENTIC."""
import re

# Match the opening answer, not quoted source text or a later limitation paragraph.
_PATTERNS = (
    r'\bno (?:credible|reliable|relevant) (?:evidence|reporting|information|articles|sources)\b',
    r'\b(?:could not|couldn\x27t|cannot|can\x27t) find (?:any )?(?:credible|reliable|relevant)\b',
    r'\b(?:the )?(?:provided )?articles(?: provided)? (?:do not|don\x27t) (?:contain|mention|discuss|cover)\b',
    r'\bthere is no (?:available )?information in (?:the )?(?:provided )?articles\b',
    r'\b(?:none of|not one of) (?:the )?(?:provided )?(?:articles|sources) (?:provided )?(?:mention|discuss|cover)\b',
)


def is_abstention(answer):
    text = str(answer or '')
    lines = [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith('#')]
    opening = (lines[0] if lines else '')[:1000]
    return any(re.search(pattern, opening, re.I) for pattern in _PATTERNS)


def clean_answer(answer):
    if not is_abstention(answer):
        return answer
    # Keep the opening no-evidence paragraph. Drop invented open questions and unrelated fact lists.
    text = re.sub(r'(?m)^\s*#{1,6}[^\n]*\n?', '', str(answer)).strip()
    parts = [p for p in text.split('\n\n') if p.strip()]
    opening = parts[0] if parts else 'No credible reporting was found for this question.'
    opening = re.sub(r'\s*\[\d+\]', '', opening)
    opening = re.split(r'(?im)^\s*(?:Key facts|References|Sources)\s*:', opening)[0].strip()
    disclaimer = re.search(r'(?is)(\*\*Disclaimer:?\*\*.*)$', str(answer))
    return opening + ('\n\n' + disclaimer.group(1) if disclaimer else '')
