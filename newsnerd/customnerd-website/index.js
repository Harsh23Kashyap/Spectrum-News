const resolveApiBaseUrl = () => {
    const isLocalHost = ["localhost", "127.0.0.1"].includes(window.location.hostname);
    const localDefaultApi = "http://127.0.0.1:8000";
    const storedOverride = window.localStorage.getItem("NEWSNERD_API_URL");
    const localStoredOverride = /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(
        String(storedOverride || "").trim()
    )
        ? storedOverride
        : "";
    const candidates = [
        window.NEWSNERD_API_URL,
        isLocalHost ? localStoredOverride : "",
        window.env?.RUNTIME?.API_URL,
        window.env?.FRONTEND_FLOW?.API_URL,
        window.env?.API_URL,
    ];

    for (const candidate of candidates) {
        const value = String(candidate || "").trim();
        if (value) {
            return value.replace(/\/+$/, "");
        }
    }

    return isLocalHost ? localDefaultApi : "http://44.200.140.10:8000";
};

const baseURL = resolveApiBaseUrl();
window.NEWSNERD_RESOLVED_API_URL = baseURL;
const disclaimer = `
DietNerd is an exploratory tool designed to enrich your conversations with a registered dietitian or registered dietitian nutritionist, who can then review your profile before providing recommendations.
Please be aware that the insights provided by DietNerd may not fully take into consideration all potential medication interactions or pre-existing conditions.
To find a local expert near you, use this website: https://www.eatright.org/find-a-nutrition-expert
`

const ANSWER_STORAGE_KEYS = [
    'generatedAnswer',
    'rawOutput',
    'referencesContent',
    'referenceObject',
    'citations',
    'allArticles',
    'headlineTopWords',
    'answerQuestion',
    'googleNewsOutput',
    'googleNewsReferencesContent',
    'googleReferenceObject',
    'googleNewsCitations',
    'timingMetrics'
];

let activeGenerationToken = 0;
let isProcessingQuery = false;

function clearAnswerStorage() {
    ANSWER_STORAGE_KEYS.forEach((key) => localStorage.removeItem(key));
}

function setAnswerQuestionContext(question) {
    localStorage.setItem('answerQuestion', String(question || '').trim());
}

/**
 * Asynchronously checks if a given user query is valid.
 *
 * @param {string} userQuery - The user query to be checked.
 * @return {Promise<Object>} A Promise that resolves to the response object.
 * @throws {Error} If the network response is not ok.
 */
async function check_valid(userQuery) {
    try {
        const response = await fetch(`${baseURL}/check_valid/${userQuery}`, {
            method: 'GET',
            headers: {
                'Accept': 'application/json',
            },
            mode: 'cors'
        });
        if (!response.ok) {
            throw new Error('Network response was not ok');
        }
        const result = await response.json();
        return result;
    } catch (error) {
        console.error('Error in query_generation:', error);
    }
}


/**
 * Generates an answer based on the given question.
 *
 * @param {string} question - The question to generate an answer for.
 * @return {Promise<Object>} A Promise that resolves to the generated answer.
 * @throws {Error} If the network response is not ok.
 */
const generate = async (question) => {
    try {
        const queryUrl = `${baseURL}/generate/${encodeURIComponent(question)}`;
        const response = await fetch(queryUrl, {
            method: 'GET',
            headers: {
                'Accept': 'application/json',
            },
            mode: 'cors'
        });
        
        if (!response.ok) {
            throw new Error('Network response was not ok');
        }

        const result = await response.json();
        return result;
    } catch (err) {
        console.error('Fetch error:', err);
        throw err;
    }
};

/**
 * Retrieves a similarity search result from the server based on the provided question.
 *
 * @param {string} question - The question to be searched.
 * @return {Promise<Object>} A promise that resolves to the similarity search result object.
 * @throws {Error} If the network response is not ok.
 */
const get_sim = async (question) => {
    try {
        const queryUrl = `${baseURL}/db_sim_search/${encodeURIComponent(question)}`;
        const response = await fetch(queryUrl, {
            method: 'GET',
            headers: {
                'Accept': 'application/json',
            },
            mode: 'cors'
        });
        
        if (!response.ok) {
            throw new Error('Network response was not ok');
        }

        const result = await response.json();
        return result;
    } catch (err) {
        console.error('Fetch error:', err);
        throw err;
    }
};

/**
 * Split the citation into its components using regex
 *
 * @param {string} citation - The citation to be parsed
 * @return {Array} An array containing the authors, title, and journal of the citation
 */
function parseCitation(citation) {
    // Split the citation into its components using regex
    citation = citation.slice(1);
    const firstDotIndex = citation.indexOf('.');
    const secondDotIndex = citation.indexOf('.', firstDotIndex + 1);
    const authors = citation.substring(3, firstDotIndex).trim();
    const title = citation.substring(firstDotIndex + 1, secondDotIndex).trim();
    const journal = citation.substring(secondDotIndex + 1).trim();
    return [authors, title, journal];
}

function getCitationScopeNote(citation) {
    if (!citation || typeof citation !== 'object') return '';
    const note = String(citation.citation_scope_note || '').trim();
    return note;
}

function withCitationScopeNote(title, citation) {
    return String(title || '').trim();
}

/**
 * Formats raw reference text by converting URLs to hyperlinks and improving formatting
 *
 * @param {string} rawText - The raw reference text to format
 * @return {string} The formatted reference text with hyperlinks
 */
const formatRawReferences = (rawText) => {
    if (!rawText || !rawText.trim()) {
        return '';
    }
    
    let formattedText = rawText.trim();
    
    // Convert URLs to hyperlinks - matches http/https URLs
    formattedText = formattedText.replace(
        /(https?:\/\/[^\s<>"]+)/gi,
        '<a href="$1" target="_blank" rel="noopener noreferrer">$1</a>'
    );
    
    // Format reference numbers [1], [2], etc. to be bold
    formattedText = formattedText.replace(
        /(\[\d+\])/g,
        '<strong>$1</strong>'
    );
    
    // Format numbered references like "1.", "2.", etc. to be bold
    formattedText = formattedText.replace(
        /^(\d+\.)\s/gm,
        '<strong>$1</strong> '
    );
    
    // Add proper line breaks between different references
    // Split by newlines and process each line
    const lines = formattedText.split(/\r?\n/);
    const processedLines = lines.map(line => {
        line = line.trim();
        if (!line) return '';
        
        // If line starts with a reference number, add extra spacing
        if (/^(\[\d+\]|\d+\.)/.test(line)) {
            return line;
        }
        
        return line;
    }).filter(line => line !== '');
    
    // Join lines with proper spacing
    formattedText = processedLines.join('<br><br>');
    
    // Format quoted titles to be italic
    formattedText = formattedText.replace(
        /"([^"]+)"/g,
        '<em>"$1"</em>'
    );
    
    // Clean up multiple spaces
    formattedText = formattedText.replace(/\s+/g, ' ');
    
    return formattedText;
};

/**
 * Formats references from the stored references content as clickable links.
 *
 * @return {string} The formatted references as a string.
 */
function safeParseStoredArray(value, fallbackLabel = 'reference data') {
    try {
        const parsed = value ? JSON.parse(value) : [];
        return Array.isArray(parsed) ? parsed : [];
    } catch (error) {
        console.error(`Error parsing ${fallbackLabel}:`, error);
        return [];
    }
}

function formatReferencesFromData(citationObj, referencesContent, sectionTitle, referenceGroup = 'main') {
    if (Array.isArray(citationObj) && citationObj.length > 0) {
        const referenceOrder = Array.from({ length: citationObj.length }, (_, i) => i + 1);
        const referenceList = referenceOrder.map((refNum) => {
            const refIndex = refNum - 1;
            const citation = citationObj[refIndex];
            if (!citation) return null;

            if (typeof citation === 'string') {
                return `<strong>[${refNum}] ${citation}</strong>`;
            }

            const title = citation.title_original || citation.title || citation.url || `Reference ${refNum}`;
            const titleWithScope = withCitationScopeNote(title, citation);
            const authorOrSource = citation.author_name || citation.source || '';
            const journalOrSource = citation.journal || citation.source || '';
            const citationToDisplay = `<strong>[${refNum}] ${titleWithScope}</br>${authorOrSource}<br>${journalOrSource}</strong>`;
            return `<a href="reference.html?ref=${refIndex}&group=${encodeURIComponent(referenceGroup)}" target="_blank">${citationToDisplay}</a>`;
        }).filter(Boolean).join('<br><br>');

        if (referenceList && referenceList.trim()) {
            return `<b>${sectionTitle}</b><br><br>${referenceList}`;
        }
    }

    if (referencesContent && referencesContent !== 'No references to be shown.') {
        const contentWithoutHeaders = referencesContent
            .replace(/^(References?:?|### References?:?|#### References?:?|\*\*References?\*\*:?)\s*/i, '')
            .trim();
        if (contentWithoutHeaders) {
            return `<b>${sectionTitle}</b><br><br>${formatRawReferences(contentWithoutHeaders)}`;
        }
    }

    return 'No references available.';
}

const formatReferences = () => {
    const referencesContent = localStorage.getItem('referencesContent') || '';
    const referenceData = localStorage.getItem('referenceObject') || localStorage.getItem('citations') || localStorage.getItem('allArticles');
    const citationObj = safeParseStoredArray(referenceData, 'reference data');
    return formatReferencesFromData(citationObj, referencesContent, 'References:', 'main');
};

const HEADLINE_STOPWORDS = new Set([
    'the', 'and', 'for', 'with', 'that', 'this', 'from', 'into', 'about', 'after', 'before',
    'between', 'against', 'under', 'over', 'through', 'while', 'where', 'when', 'what', 'which',
    'your', 'their', 'they', 'them', 'his', 'her', 'its', 'our', 'you', 'are', 'was', 'were',
    'been', 'have', 'has', 'had', 'will', 'would', 'could', 'should', 'can', 'may', 'might',
    'than', 'then', 'there', 'here', 'also', 'just', 'more', 'most', 'much', 'many', 'some',
    'news', 'latest', 'update', 'updates', 'says', 'said',
    'http', 'https', 'www', 'com', 'elpais', 'elmundo', 'vanguardia', 'clarin', 'infobae', 'nacion',
    'espanol', 'eldiario', 'reforma', 'sdpnoticias', 'universal', 'latercera', 'biobiochile', 'cnnchile',
    'diariomx', 'libertad', 'digital', 'figaro', 'parisien', 'lemonde', 'liberation', 'france24',
    'franceinfo', 'lalibre', 'radiocanada', 'lequipe',
    'abcnews', 'apnews', 'reuters', 'rutlandherald', 'ctvnews', 'washingtonpost', 'thespec',
    'independent', 'wbal', 'straitstimes', 'thestar', 'express', 'mirror', 'indiatoday',
    'timesofindia', 'sportsnet', 'kulr', 'economictimes', 'brisbanetimes', 'enca',
    'globo', 'folha', 'cnnbrasil', 'kyivpost', 'babel', 'liga', 'rbc', 'tsn', 'meduza', 'mediazona',
    'новини', 'новости', 'сегодня', 'украина', 'україна', 'сьогодні', 'россия',
    'tagesschau', 'zeit', 'spiegel', 'welt', 'handelsblatt', 'focus', 'bild', 'sport', 'nos', 'nrc', 'telegraaf',
    'infowars', 'zerohedge', 'compact',
    'los', 'las', 'del', 'por', 'para', 'con', 'sin', 'sobre', 'como', 'cuando', 'donde',
    'que', 'una', 'uno', 'unos', 'unas', 'ese', 'esa', 'estos', 'estas', 'esta', 'este',
    'hay', 'fue', 'son', 'sus', 'mas', 'muy', 'pero', 'tras', 'ante',
    'les', 'des', 'une', 'dans', 'avec', 'sans', 'pour', 'sur', 'par', 'mais', 'plus',
    'sont', 'etre', 'cette', 'cet', 'ces', 'ainsi', 'apres', 'avant', 'entre', 'leurs', 'leur',
    'der', 'die', 'das', 'und', 'mit', 'von', 'den', 'dem', 'des', 'ein', 'eine', 'einer', 'eines', 'einem',
    'im', 'in', 'am', 'auf', 'zu', 'zur', 'zum', 'nach', 'uber', 'durch', 'fur', 'ist', 'sind', 'war', 'waren',
    'auch', 'mehr', 'heute',
    'het', 'een', 'van', 'voor', 'met', 'dat', 'deze', 'dit', 'zijn', 'was', 'ook', 'maar', 'naar', 'bij', 'uit', 'nog'
]);

function normalizeWord(rawWord) {
    return String(rawWord || '')
        .toLocaleLowerCase()
        .normalize('NFD')
        .replace(/\p{M}/gu, '')
        .replace(/[^\p{L}]/gu, '');
}

function computeTopWordsFromTitles(titles, maxWords = 5) {
    const counts = new Map();
    (titles || []).forEach((title) => {
        const text = String(title || '');
        if (!text) return;
        const words = text.match(/\p{L}+/gu) || [];
        words.forEach((word) => {
            const normalized = normalizeWord(word);
            if (!normalized || normalized.length < 3) return;
            if (HEADLINE_STOPWORDS.has(normalized)) return;
            counts.set(normalized, (counts.get(normalized) || 0) + 1);
        });
    });

    return Array.from(counts.entries())
        .sort((a, b) => (b[1] - a[1]) || a[0].localeCompare(b[0]))
        .slice(0, maxWords)
        .map(([word]) => word);
}

function getTopHeadlineWords(maxWords = 5) {
    const referenceData = localStorage.getItem('referenceObject') || localStorage.getItem('citations') || localStorage.getItem('allArticles');
    const referencesContent = localStorage.getItem('referencesContent') || '';

    let citationObj;
    try {
        citationObj = referenceData ? JSON.parse(referenceData) : [];
    } catch (e) {
        console.error('Error parsing referenceObject for word cloud:', e);
        citationObj = [];
    }

    const headlineCandidates = [];
    if (Array.isArray(citationObj)) {
        citationObj.forEach((citation) => {
            if (!citation) return;
            if (typeof citation === 'string') {
                headlineCandidates.push(citation);
                return;
            }
            const sourceTitle = citation.title_original || citation.title || '';
            if (sourceTitle) headlineCandidates.push(String(sourceTitle));
        });
    }

    if (referencesContent) {
        const lines = referencesContent.split(/\r?\n/);
        lines.forEach((line) => {
            const cleanedLine = String(line || '').trim();
            if (!cleanedLine) return;
            if (!/^\[\d+\]/.test(cleanedLine)) return;

            const quoted = cleanedLine.match(/"([^"]+)"/);
            if (quoted && quoted[1]) {
                headlineCandidates.push(quoted[1]);
                return;
            }

            const compact = cleanedLine.replace(/^\[\d+\]\s*/, '');
            if (compact) headlineCandidates.push(compact);
        });
    }

    if (!headlineCandidates.length) {
        const topWordsData = localStorage.getItem('headlineTopWords');
        if (topWordsData) {
            try {
                const directWords = JSON.parse(topWordsData);
                if (Array.isArray(directWords) && directWords.length) {
                    return directWords.slice(0, maxWords).map((word, idx) => ({
                        word: normalizeWord(word),
                        count: maxWords - idx
                    })).filter((item) => item.word);
                }
            } catch (e) {
                console.error('Error parsing headlineTopWords:', e);
            }
        }
        return [];
    }

    const counts = new Map();
    headlineCandidates.forEach((title) => {
        if (!title) return;
        const words = title.match(/[A-Za-zÀ-ÖØ-öø-ÿ]+/g) || [];
        words.forEach((word) => {
            const normalized = normalizeWord(word);
            if (!normalized || normalized.length < 3) return;
            if (HEADLINE_STOPWORDS.has(normalized)) return;
            counts.set(normalized, (counts.get(normalized) || 0) + 1);
        });
    });

    return Array.from(counts.entries())
        .sort((a, b) => (b[1] - a[1]) || a[0].localeCompare(b[0]))
        .slice(0, maxWords)
        .map(([word, count]) => ({ word, count }));
}

function renderHeadlineWordCloud(referencesElement) {
    if (!referencesElement) return;

    const existingCloud = document.getElementById('headline-wordcloud-container');
    if (existingCloud) {
        existingCloud.remove();
    }

    const words = getTopHeadlineWords(5);
    if (!words.length) {
        return;
    }

    const container = document.createElement('div');
    container.id = 'headline-wordcloud-container';
    container.className = 'headline-wordcloud-container';

    const title = document.createElement('div');
    title.className = 'headline-wordcloud-title';
    title.textContent = 'Most common headline words';
    container.appendChild(title);

    const line = document.createElement('div');
    line.className = 'headline-wordcloud-line';
    line.textContent = words.map(({ word }) => word).join(', ');
    container.appendChild(line);
    referencesElement.appendChild(container);
}
  
  // Function to normalize reference numbers
  const normalizeReference = (ref) => {
    // Remove any non-digit characters and convert to a number
    return parseInt(ref.replace(/\D/g, ''), 10);
  };

/**
 * Extracts references from the given output.
 *
 * @param {string} output - The output containing references.
 * @return {Array} An array of references.
 */
const extractReferences = (output) => {
    const referenceMarkers = [
        "References:", 
        "References", 
        "Reference:", 
        "### References", 
        "### References:", 
        "#### References", 
        "#### References:", 
        "**References:**", 
        "**References**:", 
        "**References**", 
        "Reference"
      ];
      
      // Initialize referencePart as undefined
      let referencePart = undefined;
      
      // Loop through each marker and try to find a match
      for (const marker of referenceMarkers) {
        if (output.includes(marker)) {
          // Split using the first matching marker and break the loop
          referencePart = output.split(marker)[1];
          break;
        }
      }
    
    if (!referencePart) return [];
  
    // Use a regex that matches both [n] and n. formats
    const referenceRegex = /(\[\d+\]|\d+\.)/g;
    
    // Find all matches
    const matches = referencePart.match(referenceRegex) || [];
    
    // Normalize and deduplicate the matches
    const uniqueReferences = [...new Set(matches.map(normalizeReference))];
    
    // Convert back to original format, preferring [n] over n.
    return uniqueReferences.map(num => matches.find(ref => normalizeReference(ref) === num) || `[${num}]`);
  };

/**
 * Finds the citation corresponding to the given reference.
 *
 * @param {string} ref - The reference.
 * @param {Array} citations - The array of citations.
 * @return {string|undefined} The citation corresponding to the reference, or undefined if not found.
 */
const findCitation = (ref, citations) => {
  const refNumber = ref.match(/\d+/)[0];
  return citations.find((citation) => citation.startsWith(`[${refNumber}]`) || citation.startsWith(`${refNumber}.`));
};


/**
 * Returns the analysis text based on whether the citation has full text or not.
 *
 * @param {boolean} fullText - Indicates whether the citation has full text.
 * @return {string} The analysis text.
 */
const getAnalysisText = (fullText) => {
  const iconStyle = 'width: 16px; height: 16px; vertical-align: middle; margin-right: 4px;';
  const analysisText = fullText ? 'Full Text Analysis' : 'Abstract Only Analysis';
  const imageUrl = fullText ? 'assets/full_text.png' : 'assets/abstract.png';
  return `<span style="color: black; font-weight: bold; border: 1px solid ${fullText ? 'green' : 'yellow'}; padding: 2px 4px; background-color: rgba(${fullText ? '0, 128, 0' : '255, 255, 0'}, 0.1); display: inline-flex; align-items: center;"><img src="${imageUrl}" alt="${analysisText}" style="${iconStyle}"><img src="${imageUrl}" alt="${analysisText}" style="${iconStyle}">${analysisText}</span>`;
};


/**
 * Formats the input text by replacing newline characters with `<br>`,
 * double asterisks with `<strong>`, triple hashes with `<strong>`,
 * and hyphens or asterisks with `<li>`.
 *
 * @param {string} input - The input text to be formatted.
 * @param {string} disclaimer - The disclaimer to be appended to the formatted text.
 * @return {string} The formatted text.
 */
const formatText = (input,disclaimer) => {
    // Replace \n with <br>
    let formattedText = input.replace(/\n/g, '<br>');
    // Replace **text** with <strong>text</strong>
    formattedText = formattedText.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    // Replace ###
    formattedText = formattedText.replace(/### (.*?)(<br>|$)/g, '<strong>$1</strong>$2');
    // Replace "-" with <li> 
    formattedText = formattedText.replace(/[-*] (.*?)(<br>|$)/g, '<li>$1</li>');
    return formattedText;
}

function addInlineCitationHyperlinks(text, citationsObj) {
    const content = String(text || '');
    if (!content) return content;

    const citations = Array.isArray(citationsObj) ? citationsObj : [];
    if (!citations.length) return content;

    return content.replace(/\[(\d+)\]/g, (fullMatch, refNumberRaw) => {
        const refNumber = Number.parseInt(String(refNumberRaw || ''), 10);
        if (!Number.isInteger(refNumber) || refNumber < 1) {
            return fullMatch;
        }

        const citation = citations[refNumber - 1];
        if (!citation || typeof citation !== 'object') {
            return fullMatch;
        }

        const url = String(citation.url || '').trim();
        if (!url) {
            return fullMatch;
        }

        const safeUrl = url.replace(/"/g, '&quot;');
        return `<a href="${safeUrl}" target="_blank" rel="noopener noreferrer">${fullMatch}</a>`;
    });
}

function buildPdfReferencesText(referenceGroup = 'main') {
    const normalizedGroup = String(referenceGroup || 'main').trim().toLowerCase();
    const isGoogleGroup = normalizedGroup === 'google';
    const referenceData = isGoogleGroup
        ? (localStorage.getItem('googleReferenceObject') || localStorage.getItem('googleNewsCitations'))
        : (localStorage.getItem('referenceObject') || localStorage.getItem('citations') || localStorage.getItem('allArticles'));
    const referencesContent = String(
        isGoogleGroup
            ? (localStorage.getItem('googleNewsReferencesContent') || '')
            : (localStorage.getItem('referencesContent') || '')
    ).trim();

    let citationObj = [];
    try {
        citationObj = referenceData ? JSON.parse(referenceData) : [];
    } catch (e) {
        console.error('Error parsing reference data for PDF:', e);
        citationObj = [];
    }

    if (Array.isArray(citationObj) && citationObj.length) {
        const lines = [];
        citationObj.forEach((citation, idx) => {
            const refNum = idx + 1;
            if (!citation) return;

            if (typeof citation === 'string') {
                lines.push(`[${refNum}] ${citation}`);
                return;
            }

            const title = citation.title_original || citation.title || `Reference ${refNum}`;
            const titleWithScope = withCitationScopeNote(title, citation);
            const authorSource = citation.author_name || citation.source || '';
            const journalDate = [citation.journal, citation.date].filter(Boolean).join(' | ');
            const url = citation.url || '';

            lines.push(`[${refNum}] ${titleWithScope}`);
            if (authorSource) lines.push(`    ${authorSource}`);
            if (journalDate) lines.push(`    ${journalDate}`);
            if (url) lines.push(`    ${url}`);
            lines.push('');
        });

        const joined = lines.join('\n').trim();
        if (joined) return joined;
    }

    if (referencesContent && referencesContent !== "No references to be shown.") {
        return referencesContent
            .replace(/^(References?:?|### References?:?|#### References?:?|\*\*References?\*\*:?)\s*/i, '')
            .trim();
    }

    return '';
}

function normalizePdfSectionText(value) {
    return String(value || '')
        .replace(/<br\s*\/?>/gi, '\n')
        .replace(/<\/p>/gi, '\n\n')
        .replace(/<[^>]+>/g, '')
        .replace(/&nbsp;/gi, ' ')
        .replace(/&amp;/gi, '&')
        .replace(/&lt;/gi, '<')
        .replace(/&gt;/gi, '>')
        .replace(/&#39;/gi, "'")
        .replace(/&quot;/gi, '"')
        .trim();
}

/**
 * Generates a PDF document based on the formatted text content.
 */
const generatePDF = () => {
    try {
        // Check if jsPDF is available
        if (typeof window.jspdf === 'undefined') {
            console.error('jsPDF library not loaded');
            alert('PDF generation library not loaded. Please refresh the page and try again.');
            return;
        }

        const { jsPDF } = window.jspdf;
        
        // Get the latest answer payload + question context
        const currentInputQuestion = document.getElementById('question').value.trim();
        const question = (localStorage.getItem('answerQuestion') || currentInputQuestion).trim();
        const mainOutput = normalizePdfSectionText(localStorage.getItem('rawOutput') || '');
        const googleOutput = normalizePdfSectionText(localStorage.getItem('googleNewsOutput') || '');

        if ((!mainOutput && !googleOutput) || /^connecting\.{0,3}$/i.test(mainOutput || googleOutput)) {
            alert('No answer available to download. Please generate an answer first.');
            return;
        }

        // Create PDF document
        const doc = new jsPDF();
        
        // Set up document properties
        const lineHeight = 7;
        let y = 20;
        const listItemIndent = 10;
        const maxWidth = 180;
        const pageHeight = doc.internal.pageSize.height;
        const margin = 15;

        // Function to add formatted text with word wrap
        const addFormattedText = (text, startX, fontSize = 12) => {
            let x = startX;
            const lines = text.split('\n');

            lines.forEach(line => {
                x = startX;
                const isListItem = line.trim().startsWith('-');
                if (isListItem) {
                    x += listItemIndent;
                    line = line.substring(line.indexOf('-') + 1).trim();
                    doc.setFont("helvetica", "normal");
                    doc.setFontSize(fontSize);
                    doc.text('•', startX, y);
                }

                const parts = line.split(/(\*\*.*?\*\*)/);

                parts.forEach(part => {
                    if (part.startsWith('**') && part.endsWith('**')) {
                        doc.setFont("helvetica", "bold");
                        part = part.slice(2, -2);
                    } else {
                        doc.setFont("helvetica", "normal");
                    }

                    doc.setFontSize(fontSize);
                    const words = part.split(' ');
                    let currentLine = '';

                    words.forEach(word => {
                        const testLine = currentLine + (currentLine ? ' ' : '') + word;
                        const testWidth = doc.getTextWidth(testLine);

                        if (testWidth > maxWidth - x + margin) {
                            if (y > pageHeight - 20) {
                                doc.addPage();
                                y = 20;
                            }
                            doc.text(currentLine, x, y);
                            y += lineHeight;
                            currentLine = word;
                            x = isListItem ? startX + listItemIndent : startX;
                        } else {
                            currentLine = testLine;
                        }
                    });

                    if (currentLine) {
                        if (y > pageHeight - 20) {
                            doc.addPage();
                            y = 20;
                        }
                        doc.text(currentLine, x, y);
                        x += doc.getTextWidth(currentLine) + 1;
                    }
                });

                y += lineHeight;
                if (y > pageHeight - 20) {
                    doc.addPage();
                    y = 20;
                }
            });
        };

        // Add header with site information
        doc.setFontSize(14);
        doc.setFont("helvetica", "bold");
        doc.text(window.env.FRONTEND_FLOW.SITE_NAME || "Custom Nerd", margin, y);
        y += 10;
        
        // Add current date and time
        const now = new Date();
        const dateStr = now.toLocaleDateString();
        const timeStr = now.toLocaleTimeString();
        doc.setFontSize(10);
        doc.setFont("helvetica", "normal");
        doc.text(`Generated on: ${dateStr} at ${timeStr}`, margin, y);
        y += 15;

        // Add the question as a title
        doc.setFontSize(16);
        doc.setFont("helvetica", "bold");
        doc.text("Question:", margin, y);
        y += 10;
        doc.setFontSize(12);
        doc.setFont("helvetica", "normal");
        const titleLines = doc.splitTextToSize(question, maxWidth);
        titleLines.forEach(line => {
            doc.text(line, margin, y);
            y += 8;
        });
        y += 10;

        // Add separator line
        doc.setDrawColor(200, 200, 200);
        doc.line(margin, y, margin + maxWidth, y);
        y += 15;

        // Add the NewsNerd content
        doc.setFontSize(12);
        doc.setFont("helvetica", "bold");
        doc.text("NewsNerd Synthesis:", margin, y);
        y += 10;
        doc.setFont("helvetica", "normal");
        addFormattedText(mainOutput || 'No NewsNerd synthesis available for this run.', margin);

        const referencesText = normalizePdfSectionText(buildPdfReferencesText('main'));
        if (referencesText) {
            if (y > pageHeight - 35) {
                doc.addPage();
                y = 20;
            } else {
                y += 8;
            }
            doc.setFontSize(12);
            doc.setFont("helvetica", "bold");
            doc.text("NewsNerd References:", margin, y);
            y += 10;
            doc.setFont("helvetica", "normal");
            addFormattedText(referencesText, margin, 11);
        }

        const googleReferencesText = normalizePdfSectionText(buildPdfReferencesText('google'));
        const hasGoogleSection = googleOutput || googleReferencesText;
        if (hasGoogleSection) {
            if (y > pageHeight - 45) {
                doc.addPage();
                y = 20;
            } else {
                y += 10;
            }

            doc.setFontSize(12);
            doc.setFont("helvetica", "bold");
            doc.text("Google Synthesis:", margin, y);
            y += 10;
            doc.setFont("helvetica", "normal");
            addFormattedText(googleOutput || 'No Google synthesis available for this run.', margin);

            if (googleReferencesText) {
                if (y > pageHeight - 35) {
                    doc.addPage();
                    y = 20;
                } else {
                    y += 8;
                }
                doc.setFontSize(12);
                doc.setFont("helvetica", "bold");
                doc.text("Google References:", margin, y);
                y += 10;
                doc.setFont("helvetica", "normal");
                addFormattedText(googleReferencesText, margin, 11);
            }
        }

        // Generate filename with date and time
        const timestamp = now.toISOString().replace(/[:.]/g, '-').slice(0, 19);
        const filename = `${window.env.FRONTEND_FLOW.SITE_NAME || 'CustomNerd'}_${timestamp}.pdf`;

        // Save the PDF
        doc.save(filename);
        
    } catch (error) {
        console.error('Error generating PDF:', error);
        alert('Error generating PDF. Please try again.');
    }
};

async function runGeneration(
    userQuery,
    uploadArticles,
    insertPMIDs,
    searchPubmed,
    pmids,
    pdfFiles,
    sourceLanguages = ['english'],
    factuality = 'high_or_very_high',
    presentationLanguage = 'default',
    recencyDays = 7,
    recencyDaysMin = null,
    recencyDaysMax = null,
    readershipMinDaily = 50000,
    readershipMaxDaily = 20000000
) {
    const answerElement = document.getElementById('output');
    answerElement.innerText = 'Connecting...\n';
    const generationToken = ++activeGenerationToken;
    clearAnswerStorage();
    setAnswerQuestionContext(userQuery);

    const cleanedPmids = pmids.map(pmid => pmid.trim()).filter(pmid => pmid !== '');
    const formData = new FormData();
    formData.append('user_query', userQuery);
    formData.append('search_pubmed', searchPubmed);
    formData.append('search_pmid', insertPMIDs);
    formData.append('search_pdf', uploadArticles);
    const sourceLanguageList = (
        Array.isArray(sourceLanguages) && sourceLanguages.length > 0
            ? sourceLanguages
            : ['english']
    ).map((language) => String(language || '').trim().toLowerCase())
     .filter((language) => language)
     .filter((language, idx, arr) => arr.indexOf(language) === idx);
    formData.append('source_languages', JSON.stringify(sourceLanguageList));
    formData.append('source_language', sourceLanguageList[0]);
    formData.append('factuality', factuality);
    formData.append('presentation_language', presentationLanguage);
    const normalizedRecencyMinDays = Number.isFinite(Number(recencyDaysMin))
        ? Math.max(0, Number.parseInt(String(recencyDaysMin), 10) || 0)
        : 0;
    const normalizedRecencyMaxDays = Number.isFinite(Number(recencyDaysMax))
        ? Math.max(normalizedRecencyMinDays, Number.parseInt(String(recencyDaysMax), 10) || normalizedRecencyMinDays)
        : Math.max(normalizedRecencyMinDays, Number.parseInt(String(recencyDays), 10) || 7);
    formData.append('recency_days', String(normalizedRecencyMaxDays));
    formData.append('recency_days_min', String(normalizedRecencyMinDays));
    formData.append('recency_days_max', String(normalizedRecencyMaxDays));
    const normalizedReadershipMinDaily = Math.max(0, Number.parseInt(String(readershipMinDaily), 10) || 0);
    const normalizedReadershipMaxDaily = Math.max(
        normalizedReadershipMinDaily,
        Math.min(20000000, Number.parseInt(String(readershipMaxDaily), 10) || 20000000)
    );
    formData.append('readership_min_daily', String(normalizedReadershipMinDaily));
    formData.append('readership_max_daily', String(normalizedReadershipMaxDaily));
    formData.append('pmids', JSON.stringify(cleanedPmids));
    pdfFiles.forEach((file) => formData.append('files', file));
    return new Promise(async (resolve, reject) => {
        const pollForFinalResult = async (sessionId, timeoutMs = 12 * 60 * 1000) => {
            const pollStart = Date.now();
            while (Date.now() - pollStart < timeoutMs) {
                try {
                    const pollResponse = await fetch(`${baseURL}/session_result?session_id=${encodeURIComponent(sessionId)}`, {
                        method: 'GET',
                        mode: 'cors'
                    });
                    if (pollResponse.ok) {
                        const pollData = await pollResponse.json();
                        const resultPayload = pollData?.result;
                        if (resultPayload && typeof resultPayload === 'object' && resultPayload.end_output) {
                            return resultPayload;
                        }
                        if (pollData?.status === 'failed' && resultPayload) {
                            return resultPayload;
                        }
                    }
                } catch (pollError) {
                    console.error('Polling /session_result failed:', pollError);
                }
                await new Promise((r) => setTimeout(r, 2000));
            }
            return null;
        };

        try {
            const response = await fetch(`${baseURL}/process_detailed_combined_query`, {
                method: 'POST',
                body: formData,
                mode: 'cors'
            });

            if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);

            const data = await response.json();
            const sessionId = data.session_id;
            let finalResponseReceived = false;
            let sseErrorCount = 0;
            const sessionStartMs = Date.now();
            const maxStreamWaitMs = 12 * 60 * 1000;
            let lastStreamMessageMs = Date.now();
            const maxSilentMs = 20 * 1000;
            const maxRetryCount = 4;

            answerElement.innerText += `Got session_id: ${sessionId}\nAnalyzing the user question...\n`;
            const eventSource = new EventSource(`${baseURL}/sse?session_id=${sessionId}`);
            eventSource.onmessage = (event) => {
                let data;
                try {
                    data = JSON.parse(event.data);
                } catch (parseError) {
                    console.error('Failed to parse SSE payload:', parseError);
                    return;
                }
                lastStreamMessageMs = Date.now();
                const payload = Object.prototype.hasOwnProperty.call(data, 'update') ? data.update : data;

                if (typeof payload === 'string') {
                    answerElement.innerText += `${payload}\n`;
                    return;
                }

                if (payload && typeof payload === 'object' && payload.end_output) {
                    if (generationToken !== activeGenerationToken) {
                        return;
                    }
                    finalResponseReceived = true;
                    localStorage.setItem('generatedAnswer', JSON.stringify(payload)); // Store answer
                    eventSource.close();
                    resolve();
                }
            };

            eventSource.onerror = (error) => {
                console.error('EventSource failed:', error);
                if (finalResponseReceived) {
                    return;
                }

                const elapsedMs = Date.now() - sessionStartMs;
                if (elapsedMs > maxStreamWaitMs) {
                    answerElement.innerText += 'Error: stream timed out\n';
                    eventSource.close();
                    reject(new Error('SSE stream timed out before final response'));
                    return;
                }

                if (eventSource.readyState === EventSource.CONNECTING) {
                    sseErrorCount += 1;
                    if (sseErrorCount <= 3 || sseErrorCount % 5 === 0) {
                        answerElement.innerText += 'Connection hiccup. Retrying stream...\n';
                    }
                    const silentForMs = Date.now() - lastStreamMessageMs;
                    if (sseErrorCount >= maxRetryCount || silentForMs > maxSilentMs) {
                        answerElement.innerText += 'Stream disconnected. Fetching final result...\n';
                        eventSource.close();
                        pollForFinalResult(sessionId).then((fallbackPayload) => {
                            if (fallbackPayload && fallbackPayload.end_output) {
                                if (generationToken !== activeGenerationToken) {
                                    reject(new Error('Stale generation response ignored'));
                                    return;
                                }
                                localStorage.setItem('generatedAnswer', JSON.stringify(fallbackPayload));
                                finalResponseReceived = true;
                                resolve();
                            } else {
                                answerElement.innerText += 'Could not recover this session. Please submit again.\n';
                                reject(new Error('SSE stream disconnected'));
                            }
                        }).catch((fallbackError) => {
                            console.error('Fallback polling failed:', fallbackError);
                            reject(new Error('SSE stream disconnected'));
                        });
                    }
                    return;
                }

                answerElement.innerText += 'Event stream closed. Fetching final result...\n';
                pollForFinalResult(sessionId).then((fallbackPayload) => {
                    if (fallbackPayload && fallbackPayload.end_output) {
                        if (generationToken !== activeGenerationToken) {
                            reject(new Error('Stale generation response ignored'));
                            return;
                        }
                        localStorage.setItem('generatedAnswer', JSON.stringify(fallbackPayload));
                        finalResponseReceived = true;
                        resolve();
                    } else {
                        reject(error || new Error('SSE stream closed unexpectedly'));
                    }
                }).catch((fallbackError) => {
                    console.error('Fallback polling failed:', fallbackError);
                    reject(error || new Error('SSE stream closed unexpectedly'));
                });
            };

        } catch (error) {
            console.error('Error:', error);
            answerElement.innerText += `Error: ${error.message}\n`;
            reject(error);
        }
    });
}

/**
 * Retrieves an answer, either from stored generation results or from the database.
 *
 * @param {string} question - The question to retrieve an answer for.
 * @return {Promise<string>} The answer.
 */
function splitOutputAndReferences(output, citationsObj) {
    let mainContent = String(output || '');
    let referencesContent = '';
    let hasActualReferences = false;

    const referenceSectionRegex = /(?:^|\n)\s{0,3}(?:\*\*)?(?:(?:google\s+news\s+)?references?|referencias?|références?)(?:\*\*)?\s*:?[\t ]*(?:\n|$)/gim;
    let splitIndex = -1;
    let match;
    while ((match = referenceSectionRegex.exec(mainContent)) !== null) {
        const candidateIndex = match.index;
        if (candidateIndex < Math.floor(mainContent.length * 0.55)) {
            continue;
        }
        const tail = mainContent.slice(candidateIndex);
        if (/\[\d+\]|\n\s*\d+\.\s|https?:\/\//i.test(tail)) {
            splitIndex = candidateIndex;
            break;
        }
    }

    if (splitIndex >= 0) {
        referencesContent = mainContent.substring(splitIndex).trim();
        mainContent = mainContent.substring(0, splitIndex).trim();
    }

    if (referencesContent) {
        const extractedRefs = extractReferences(referencesContent);
        hasActualReferences = extractedRefs && extractedRefs.length > 0;
        if (!hasActualReferences) {
            const contentWithoutHeaders = referencesContent
                .replace(/^(Google News References?:?|References?:?|### References?:?|#### References?:?|\*\*References?\*\*:?)\s*/i, '')
                .trim();
            if (contentWithoutHeaders && contentWithoutHeaders.length > 10) {
                hasActualReferences = true;
            }
        }
    }

    if (!hasActualReferences && Array.isArray(citationsObj) && citationsObj.length > 0) {
        referencesContent = citationsObj.map((_, index) => `[${index + 1}]`).join('\n');
        hasActualReferences = true;
    }

    if (!hasActualReferences) {
        referencesContent = 'No references to be shown.';
    }

    return { mainContent, referencesContent };
}

function extractLegacyGoogleSection(output) {
    const fullOutput = String(output || '');
    if (!fullOutput) {
        return { mainOutput: '', googleOutput: '' };
    }

    const googleSectionRegex = /(?:^|\n)\s{0,3}(?:\*\*)?google\s+news\s+synthesis(?:\s*\(recency\s+only\))?(?:\*\*)?\s*:?/im;
    const match = googleSectionRegex.exec(fullOutput);
    if (!match || typeof match.index !== 'number') {
        return { mainOutput: fullOutput, googleOutput: '' };
    }

    return {
        mainOutput: fullOutput.slice(0, match.index).trim(),
        googleOutput: fullOutput.slice(match.index).trim(),
    };
}

function cleanGoogleNewsMainContent(value) {
    let output = String(value || '').trim();
    if (!output) return output;
    output = output.replace(/^\s*(?:\*\*)?(?:google news synthesis\s*\(recency only\)|google news synthesis)(?:\*\*)?\s*:?/gim, '').trim();
    return output;
}

function decodeHTML(html) {
    const txt = document.createElement('textarea');
    txt.innerHTML = html;
    return txt.value;
}

function isPlaceholderThumbnailUrl(value) {
    const normalized = String(value || '').trim().toLowerCase();
    if (!normalized) return true;
    return [
        'news.google.com',
        'news.googleusercontent.com',
        'googlelogo',
        'googleusercontent.com',
        'gstatic.com',
        'ggpht.com',
        'googleapis.com',
        'google.com/images',
        'encrypted-tbn0.gstatic.com',
        'lh3.googleusercontent.com',
        'lh4.googleusercontent.com',
        'lh5.googleusercontent.com',
        'lh6.googleusercontent.com',
        'images.google.com',
        'feedburner.com',
    ].some((marker) => normalized.includes(marker));
}

function getArticleThumbnailUrl(article) {
    const raw = article?.resolved_thumbnail_url || article?.thumbnail_url || article?.image_url || article?.urlToImage || article?.image || '';
    const value = String(raw || '').trim();
    if (!value) return '';
    if (!/^https?:\/\//i.test(value)) return '';
    if (isPlaceholderThumbnailUrl(value)) return '';
    return value;
}

function normalizeFeaturedArticle(featuredArticle, fallbackSourceUrl = '') {
    if (!featuredArticle || typeof featuredArticle !== 'object') return null;
    const imageUrl = getArticleThumbnailUrl(featuredArticle) || String(featuredArticle.image_url || featuredArticle.thumbnail_url || featuredArticle.resolved_thumbnail_url || '').trim();
    if (!imageUrl) return null;
    const title = String(featuredArticle.title_original || featuredArticle.title || 'Featured article').trim();
    const source = String(featuredArticle.source || '').trim();
    const sourceUrl = String(
        featuredArticle.resolved_source_url
        || featuredArticle.source_url
        || featuredArticle.url
        || fallbackSourceUrl
        || '#'
    ).trim() || '#';
    return {
        title,
        source,
        source_url: sourceUrl,
        image_url: imageUrl,
        thumbnail_url: imageUrl,
        resolved_thumbnail_url: imageUrl,
        resolved_source_url: sourceUrl,
    };
}

function getFeaturedArticleWithImage(citations, options = {}) {
    const items = Array.isArray(citations) ? citations : [];
    return items.find((article) => Boolean(getArticleThumbnailUrl(article))) || null;
}

function buildArticleVisualStrip(citations, options = {}) {
    const featuredArticle = normalizeFeaturedArticle(options.featuredArticle, options.featuredSourceUrl)
        || getFeaturedArticleWithImage(citations, options);
    if (featuredArticle) {
        const imageUrl = getArticleThumbnailUrl(featuredArticle) || String(featuredArticle.image_url || featuredArticle.thumbnail_url || featuredArticle.resolved_thumbnail_url || '').trim();
        const title = String(featuredArticle?.title || featuredArticle?.title_original || 'Featured article').trim();
        const source = String(featuredArticle?.source || '').trim();
        const sourceUrl = String(featuredArticle?.resolved_source_url || featuredArticle?.source_url || featuredArticle?.url || '#').trim() || '#';
        return `
            <div class="article-visual-hero">
                <a class="article-visual-hero-link" href="${escapeHtml(sourceUrl)}" target="_blank" rel="noreferrer noopener" title="${escapeHtml(title)}">
                    <div class="article-visual-hero-media">
                        <img class="article-visual-hero-image" src="${escapeHtml(imageUrl)}" alt="${escapeHtml(title)}" loading="lazy" decoding="async" referrerpolicy="no-referrer">
                        <div class="article-visual-hero-overlay">
                            <div class="article-visual-hero-kicker">Featured article image</div>
                            <div class="article-visual-hero-title">${escapeHtml(title)}</div>
                            ${source ? `<div class="article-visual-hero-source">${escapeHtml(source)}</div>` : ''}
                        </div>
                    </div>
                </a>
            </div>
        `;
    }

    const emptyTitle = options.emptyState
        ? 'No representative image'
        : 'No extracted image found';
    const emptyCopy = options.emptyState
        ? 'The result set was too thin or image metadata was unavailable.'
        : 'The top matched articles did not expose a usable extracted image.';
    return `
        <div class="article-visual-empty-shell">
            <div class="article-visual-empty">
                <div class="article-visual-empty-title">${escapeHtml(emptyTitle)}</div>
                <div class="article-visual-empty-copy">${escapeHtml(emptyCopy)}</div>
            </div>
        </div>
    `;
}

function renderContentWithVisuals(content, citations, options = {}) {
    const stripped = buildArticleVisualStrip(citations, options);
    const body = String(content || '').trim();
    if (!stripped && !body) return '';
    return `${stripped}${body ? `<div class="article-visual-body">${body}</div>` : ''}`;
}

function escapeHtml(value) {
    return String(value || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function formatTimingSeconds(value) {
    const n = Number(value);
    if (!Number.isFinite(n)) return '--';
    if (n >= 100) return `${n.toFixed(0)}s`;
    if (n >= 10) return `${n.toFixed(1)}s`;
    return `${n.toFixed(2)}s`;
}

function renderTimingMetrics(answerPayload) {
    const timingEl = document.getElementById('timing-metrics');
    if (!timingEl) return;

    if (!answerPayload || typeof answerPayload !== 'object') {
        timingEl.classList.add('hidden');
        timingEl.style.display = 'none';
        timingEl.innerHTML = '';
        return;
    }

    const timingMetrics = answerPayload?.timingMetrics && typeof answerPayload.timingMetrics === 'object'
        ? answerPayload.timingMetrics
        : null;
    const stageEntries = Object.entries(timingMetrics?.stages_seconds || {})
        .filter(([, seconds]) => Number.isFinite(Number(seconds)))
        .sort((a, b) => Number(b[1]) - Number(a[1]));

    if (!timingMetrics || !stageEntries.length) {
        timingEl.innerHTML = `
            <div class="timing-title">Performance Timing</div>
            <div class="timing-inline">Timing data was not included in this response.</div>
            <div class="timing-inline">Run a fresh query (not a cached/similar-history result) to see stage timings.</div>
        `;
        timingEl.classList.remove('hidden');
        timingEl.style.display = 'block';
        return;
    }

    const isGoogleStage = (stageName) => String(stageName || '').includes('google');
    const splitStages = (entries) => {
        const newsnerd = [];
        const google = [];
        entries.forEach((entry) => {
            if (isGoogleStage(entry[0])) {
                google.push(entry);
            } else {
                newsnerd.push(entry);
            }
        });
        return { newsnerd, google };
    };

    const buildRowsHtml = (rows) => {
        if (!rows.length) {
            return `<div class="timing-empty">No timing rows.</div>`;
        }
        return rows
            .map(([stage, seconds]) => {
                return `<div class="timing-stage">${escapeHtml(stage)}</div><div class="timing-value">${escapeHtml(formatTimingSeconds(seconds))}</div>`;
            })
            .join('');
    };

    const buildLanguageRows = (items) => {
        if (!items.length) return `<div class="timing-empty">No per-language timing rows.</div>`;
        return items.map(([lang, details]) => {
            const secs = formatTimingSeconds(details?.elapsed_seconds);
            const count = Number.isFinite(Number(details?.collected_articles))
                ? `${Number(details.collected_articles)} articles`
                : 'articles --';
            return `<div class="timing-stage">${escapeHtml(lang)}</div><div class="timing-value">${escapeHtml(secs)} (${escapeHtml(count)})</div>`;
        }).join('');
    };

    const buildMiniRow = (label, value) => {
        return `<div class="timing-mini"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></div>`;
    };

    const buildTranslationRows = (rows) => {
        const normalizedRows = (rows || []).filter(([, details]) => details && typeof details === 'object');
        if (!normalizedRows.length) {
            return `<div class="timing-empty">No translation timing rows.</div>`;
        }
        return normalizedRows.map(([label, details]) => {
            const secs = formatTimingSeconds(details?.seconds);
            const target = String(details?.target_language || '').trim();
            const attempted = details?.attempted === true;
            const translated = details?.translated === true;
            let status = '';
            if (Object.prototype.hasOwnProperty.call(details || {}, 'attempted')) {
                status = attempted
                    ? (translated ? 'translated' : 'not translated')
                    : 'not needed';
            } else if (Object.prototype.hasOwnProperty.call(details || {}, 'translated')) {
                status = translated ? 'translated' : 'not translated';
            }
            const suffixParts = [];
            if (target) suffixParts.push(`target: ${target}`);
            if (status) suffixParts.push(status);
            const suffix = suffixParts.length ? ` (${suffixParts.join(', ')})` : '';
            return `<div class="timing-stage">${escapeHtml(label)}</div><div class="timing-value">${escapeHtml(secs)}${escapeHtml(suffix)}</div>`;
        }).join('');
    };

    const buildAggregateRows = (entries, valueFormatter) => {
        const normalized = (entries || []).filter(([, details]) => details && typeof details === 'object');
        if (!normalized.length) {
            return `<div class="timing-empty">No rows.</div>`;
        }
        return normalized.map(([label, details]) => {
            const displayValue = valueFormatter ? valueFormatter(details) : formatTimingSeconds(details?.seconds);
            return `<div class="timing-stage">${escapeHtml(label)}</div><div class="timing-value">${escapeHtml(displayValue)}</div>`;
        }).join('');
    };

    const totalSeconds = formatTimingSeconds(timingMetrics.total_seconds);
    const newsnerdLanguages = Object.entries(timingMetrics.languages?.newsnerd_collection || {});
    const googleLanguages = Object.entries(timingMetrics.languages?.google_news_collection || {});
    const newsnerdWorkerCount = Number(timingMetrics.parallel_workers?.newsnerd_language_workers || 0);
    const googleWorkerCount = Number(timingMetrics.parallel_workers?.google_news_language_workers || 0);
    const translationMetrics = timingMetrics.translation && typeof timingMetrics.translation === 'object'
        ? timingMetrics.translation
        : {};
    const pipelineCounts = timingMetrics.pipeline_counts && typeof timingMetrics.pipeline_counts === 'object'
        ? timingMetrics.pipeline_counts
        : {};
    const translationEstimates = timingMetrics.translation_estimates && typeof timingMetrics.translation_estimates === 'object'
        ? timingMetrics.translation_estimates
        : {};
    const translationAggregate = translationMetrics.aggregate && typeof translationMetrics.aggregate === 'object'
        ? translationMetrics.aggregate
        : {};
    const translationPairEntries = Object.entries(translationAggregate.by_pair || {})
        .sort((a, b) => Number((b[1] || {}).seconds || 0) - Number((a[1] || {}).seconds || 0));
    const translationSourceEntries = Object.entries(translationAggregate.by_source_language || {})
        .sort((a, b) => Number((b[1] || {}).seconds || 0) - Number((a[1] || {}).seconds || 0));
    const translationPhaseEntries = Object.entries(translationAggregate.by_phase || {})
        .sort((a, b) => Number((b[1] || {}).seconds || 0) - Number((a[1] || {}).seconds || 0));
    const translationPairRows = buildAggregateRows(
        translationPairEntries,
        (details) => `${formatTimingSeconds(details?.seconds)} (${Number(details?.calls || 0)} calls)`
    );
    const translationSourceRows = buildAggregateRows(
        translationSourceEntries,
        (details) => `${formatTimingSeconds(details?.seconds)} (${Number(details?.calls || 0)} calls)`
    );
    const translationPhaseRows = buildAggregateRows(
        translationPhaseEntries,
        (details) => `${formatTimingSeconds(details?.seconds)} (${Number(details?.calls || 0)} calls)`
    );

    const { newsnerd: newsnerdStages, google: googleStages } = splitStages(stageEntries);
    const newsnerdStageTotal = newsnerdStages.reduce((sum, [, secs]) => sum + Number(secs || 0), 0);
    const googleStageTotal = googleStages.reduce((sum, [, secs]) => sum + Number(secs || 0), 0);
    const commonStageRows = buildRowsHtml(stageEntries);
    const commonTranslationRows = buildTranslationRows([
        ['Query -> English (relevance)', translationMetrics.query_for_relevance],
    ]);
    const newsnerdTranslationRows = buildTranslationRows([
        ['Synthesis -> Presentation language', translationMetrics.newsnerd_output],
        ['No-articles message -> Presentation language', translationMetrics.no_articles_output],
    ]);
    const googleTranslationRows = buildTranslationRows([
        ['Google synthesis -> Presentation language', translationMetrics.google_news_output],
    ]);

    timingEl.innerHTML = `
        <div class="timing-shell">
            <div class="timing-title">Performance Timing</div>
            <div class="timing-total-line">Total runtime: <strong>${escapeHtml(totalSeconds)}</strong></div>
            <div class="timing-common">
                <div class="timing-subtitle">Common Stats</div>
                <div class="timing-mini-grid timing-mini-grid-common">
                    ${buildMiniRow('NewsNerd workers', newsnerdWorkerCount || '--')}
                    ${buildMiniRow('Google workers', googleWorkerCount || '--')}
                    ${buildMiniRow('NewsNerd subtotal', formatTimingSeconds(newsnerdStageTotal))}
                    ${buildMiniRow('Google subtotal', formatTimingSeconds(googleStageTotal))}
                </div>
                <div class="timing-subtitle">Translation</div>
                <div class="timing-grid">${commonTranslationRows}</div>
                <div class="timing-subtitle">Translation by Language Pair</div>
                <div class="timing-grid">${translationPairRows}</div>
                <div class="timing-subtitle">Translation by Source Language</div>
                <div class="timing-grid">${translationSourceRows}</div>
                <div class="timing-subtitle">Translation by Pipeline Phase</div>
                <div class="timing-grid">${translationPhaseRows}</div>
                <div class="timing-subtitle">Pipeline Counts</div>
                <div class="timing-mini-grid timing-mini-grid-common">
                    ${buildMiniRow('Retrieved', Number(pipelineCounts.retrieved_count || 0))}
                    ${buildMiniRow('Kept after prefilter', Number(pipelineCounts.kept_after_prefilter_count || 0))}
                    ${buildMiniRow('Dropped after prefilter', Number(pipelineCounts.dropped_after_prefilter_count || 0))}
                    ${buildMiniRow('Translated', Number(pipelineCounts.translated_count || 0))}
                    ${buildMiniRow('Summarized', Number(pipelineCounts.summarized_count || 0))}
                </div>
                <div class="timing-subtitle">Translation Saved (Estimate)</div>
                <div class="timing-mini-grid timing-mini-grid-common">
                    ${buildMiniRow('Dropped pre-translation', Number(translationEstimates.pretranslation_dropped_article_count || 0))}
                    ${buildMiniRow('Saved translation calls', Number(translationEstimates.estimated_saved_translation_calls || 0))}
                    ${buildMiniRow('Saved translation time', formatTimingSeconds(translationEstimates.estimated_saved_translation_seconds || 0))}
                </div>
                <div class="timing-subtitle">Combined Stage Breakdown</div>
                <div class="timing-grid">${commonStageRows}</div>
            </div>
            <div class="timing-results-content">
                <div class="timing-panel">
                    <div class="timing-panel-heading">NewsNerd Synthesis Stats</div>
                    <div class="timing-mini-grid">
                        ${buildMiniRow('Workers', newsnerdWorkerCount || '--')}
                        ${buildMiniRow('Stage subtotal', formatTimingSeconds(newsnerdStageTotal))}
                    </div>
                    <div class="timing-subtitle">Stages</div>
                    <div class="timing-grid">${buildRowsHtml(newsnerdStages)}</div>
                    <div class="timing-subtitle">Translation</div>
                    <div class="timing-grid">${newsnerdTranslationRows}</div>
                    <div class="timing-subtitle">Per-language collection</div>
                    <div class="timing-grid">${buildLanguageRows(newsnerdLanguages)}</div>
                </div>
                <div class="timing-panel">
                    <div class="timing-panel-heading">Google News Synthesis Stats</div>
                    <div class="timing-mini-grid">
                        ${buildMiniRow('Workers', googleWorkerCount || '--')}
                        ${buildMiniRow('Stage subtotal', formatTimingSeconds(googleStageTotal))}
                    </div>
                    <div class="timing-subtitle">Stages</div>
                    <div class="timing-grid">${buildRowsHtml(googleStages)}</div>
                    <div class="timing-subtitle">Translation</div>
                    <div class="timing-grid">${googleTranslationRows}</div>
                    <div class="timing-subtitle">Per-language collection</div>
                    <div class="timing-grid">${buildLanguageRows(googleLanguages)}</div>
                </div>
            </div>
        </div>
    `;
    timingEl.classList.remove('hidden');
    timingEl.style.display = 'block';
}

const getAnswer = async (question) => {
    const storedAnswer = localStorage.getItem('generatedAnswer');
    if (!storedAnswer) {
        return null;
    }

    let parsedAnswer;
    try {
        parsedAnswer = JSON.parse(storedAnswer);
    } catch (error) {
        console.error('Error parsing generatedAnswer payload:', error);
        return null;
    }

    const output = String(parsedAnswer.end_output || '');
    const citations_obj = Array.isArray(parsedAnswer.citations_obj) ? parsedAnswer.citations_obj : [];
    const headline_top_words = Array.isArray(parsedAnswer.headline_top_words) ? parsedAnswer.headline_top_words : [];
    const timing_metrics = parsedAnswer.timing_metrics && typeof parsedAnswer.timing_metrics === 'object'
        ? parsedAnswer.timing_metrics
        : null;
    const google_news_output_raw = String(parsedAnswer.google_news_end_output || '').trim();
    const google_news_citations_obj = Array.isArray(parsedAnswer.google_news_citations_obj)
        ? parsedAnswer.google_news_citations_obj
        : [];
    const featured_article_image = parsedAnswer.featured_article_image && typeof parsedAnswer.featured_article_image === 'object'
        ? parsedAnswer.featured_article_image
        : null;
    const google_news_featured_article_image = parsedAnswer.google_news_featured_article_image && typeof parsedAnswer.google_news_featured_article_image === 'object'
        ? parsedAnswer.google_news_featured_article_image
        : null;

    const legacySplit = extractLegacyGoogleSection(output);
    const outputForMainSection = google_news_output_raw ? output : legacySplit.mainOutput;
    const googleOutputEffective = google_news_output_raw || legacySplit.googleOutput;
    const googleCitationSource = Array.isArray(google_news_citations_obj) && google_news_citations_obj.length > 0
        ? google_news_citations_obj
        : citations_obj;

    const splitMain = splitOutputAndReferences(outputForMainSection, citations_obj);
    let mainContent = String(splitMain.mainContent || '');
    let referencesContent = String(splitMain.referencesContent || '');

    let disclaimer = '';
    if (referencesContent) {
        const disclaimerPatterns = [
            /\*\*Disclaimer:\*\*.*$/m,
            /Disclaimer:.*$/m,
            /\*\*Disclaimer\*\*.*$/m,
            /Note:.*$/m
        ];
        for (const pattern of disclaimerPatterns) {
            const disclaimerMatch = referencesContent.match(pattern);
            if (disclaimerMatch) {
                disclaimer = disclaimerMatch[0];
                referencesContent = referencesContent.replace(pattern, '').trim();
                break;
            }
        }
    }

    mainContent = mainContent.replace(/(^|\n)(\d+)\.\s/g, '\n\n$2. ');
    if (disclaimer) {
        mainContent += `\n\n${disclaimer}`;
    }

    localStorage.setItem('rawOutput', outputForMainSection);
    setAnswerQuestionContext(question || document.getElementById('question')?.value || '');
    localStorage.setItem('referencesContent', referencesContent);
    localStorage.setItem('referenceObject', JSON.stringify(citations_obj));
    localStorage.setItem('citations', JSON.stringify(citations_obj));
    localStorage.setItem('allArticles', JSON.stringify(citations_obj));
    localStorage.setItem('headlineTopWords', JSON.stringify(headline_top_words));

    const inferredTopWords = Array.isArray(citations_obj)
        ? computeTopWordsFromTitles(
            citations_obj.map((citation) => {
                if (!citation) return '';
                if (typeof citation === 'string') return citation;
                return citation.title_original || citation.title || '';
            }),
            5
        )
        : [];
    const directTopWords = headline_top_words.filter(Boolean).slice(0, 5);
    const fallbackTopWords = getTopHeadlineWords(5).map((item) => item.word).filter(Boolean);
    const resolvedTopWords = inferredTopWords.length ? inferredTopWords : (directTopWords.length ? directTopWords : fallbackTopWords);

    if (resolvedTopWords.length) {
        const wordsLine = `Most common headline words: ${resolvedTopWords.join(', ')}`;
        const disclaimerMatch = mainContent.match(/\n\n(?:\*\*?Disclaimer|Disclaimer|Descargo de responsabilidad)/i);
        if (disclaimerMatch) {
            const insertAt = disclaimerMatch.index;
            mainContent = `${mainContent.slice(0, insertAt)}\n\n${wordsLine}${mainContent.slice(insertAt)}`;
        } else {
            mainContent += `\n\n${wordsLine}`;
        }
    }

    mainContent = addInlineCitationHyperlinks(mainContent, citations_obj);

    let googleMainContent = '';
    let googleReferencesContent = 'No references to be shown.';
    if (googleOutputEffective) {
        const splitGoogle = splitOutputAndReferences(googleOutputEffective, googleCitationSource);
        googleMainContent = addInlineCitationHyperlinks(
            cleanGoogleNewsMainContent(splitGoogle.mainContent || ''),
            googleCitationSource
        );
        googleReferencesContent = splitGoogle.referencesContent || 'No references to be shown.';
    } else {
        googleMainContent = 'No Google News supplemental articles matched the selected recency window.';
        googleReferencesContent = 'No Google News references to show for this run.';
    }

    localStorage.setItem('googleNewsOutput', googleMainContent);
    localStorage.setItem('googleNewsReferencesContent', googleReferencesContent);
    localStorage.setItem('googleReferenceObject', JSON.stringify(googleCitationSource));
    localStorage.setItem('googleNewsCitations', JSON.stringify(googleCitationSource));
    localStorage.setItem('timingMetrics', JSON.stringify(timing_metrics || {}));

    return {
        mainContent,
        referencesContent,
        citationsObj: citations_obj,
        featuredArticleImage: featured_article_image,
        timingMetrics: timing_metrics,
        googleMainContent,
        googleReferencesContent,
        googleCitationsObj: googleCitationSource,
        googleFeaturedArticleImage: google_news_featured_article_image,
    };
};

/**
 * Detects background color and sets appropriate text colors for glass elements
 */
function updateGlassElementColors() {
    const bodyBgColor = window.getComputedStyle(document.body).backgroundColor;
    const root = document.documentElement;
    
    // Parse RGB values from computed style
    const rgbMatch = bodyBgColor.match(/rgb\((\d+),\s*(\d+),\s*(\d+)\)/);
    if (rgbMatch) {
        const r = parseInt(rgbMatch[1]);
        const g = parseInt(rgbMatch[2]);
        const b = parseInt(rgbMatch[3]);
        
        // Calculate luminance to determine if background is dark or light
        const luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
        
        // Get submit button color from user_env.js
        const submitButtonColor = window.env?.FRONTEND_FLOW?.STYLES?.SUBMIT_BUTTON_BG || '#007bff';
        
        if (luminance < 0.5) {
            // Dark background - use light colors
            root.style.setProperty('--text-color', '#ffffff');
            root.style.setProperty('--border-color', 'rgba(255, 255, 255, 0.3)');
            root.style.setProperty('--accent-text-color', submitButtonColor);
            root.style.setProperty('--accent-border-color', submitButtonColor + '66'); // Add transparency
        } else {
            // Light background - use dark colors
            root.style.setProperty('--text-color', '#1a202c');
            root.style.setProperty('--border-color', 'rgba(255, 255, 255, 0.2)');
            root.style.setProperty('--accent-text-color', submitButtonColor);
            root.style.setProperty('--accent-border-color', submitButtonColor + '4D'); // Add transparency
        }
    }
}

/**
 * Triggers the smooth color change animation for the submit button
 */
function triggerSubmitAnimation() {
    const submitButton = document.getElementById('submit');
    
    // Add smooth color change animation
    submitButton.classList.add('submitting');
    
    // Remove animation class after animation completes
    setTimeout(() => {
        submitButton.classList.remove('submitting');
        submitButton.style.backgroundColor = "#ccc";  // Grey out button
        submitButton.style.cursor = "not-allowed";
    }, 600);
}

/**
 * Handles the click event of the submit button.
 * 
 * @returns {Promise<void>} A Promise that resolves when the function completes.
 */
document.getElementById('submit').addEventListener('click', async () => {
    const submitButton = document.getElementById('submit');
    
    // Trigger smooth color change animation
    triggerSubmitAnimation();

    const question = document.getElementById('question').value.trim();

    const answerElement = document.getElementById('output');
    const referencesElement = document.getElementById('references');
    const googleResultsElement = document.getElementById('google-news-results');
    const googleOutputElement = document.getElementById('google-output');
    const googleReferencesElement = document.getElementById('google-references');
    const resultsElement = document.getElementById('results');
    const hintElement = document.querySelector('.hint');
    const generatePdfButton = document.getElementById('generate-pdf-button');
    const exampleQuestions = document.getElementById('example-questions');
    
    // Hide example questions and show "Did you know" section
    // exampleQuestions.classList.add('hidden');
    // let currentFactIndex = Math.floor(Math.random() * facts.length);
    
    // Set initial content
    // exampleQuestions.innerHTML = `
    //     <h3>Did You Know?</h3>
    //     <div style="text-align: center">
    //         <div class="fact-display">${facts[currentFactIndex]}</div>
    //         <div style="padding: 20px"></div>
    //     </div>
    // `;
    
    // Update fact every second
    // setInterval(() => {
    //     currentFactIndex = (currentFactIndex + 1) % facts.length;
    //     const factElement = exampleQuestions.querySelector('.fact-display');
    //     if (factElement) {
    //         factElement.textContent = facts[currentFactIndex];
    //     }
    // }, 2000);

    // Reset UI
    resultsElement.style.display = 'none';
    if (googleResultsElement) {
        googleResultsElement.classList.add('hidden');
        googleResultsElement.style.display = 'none';
    }
    generatePdfButton.classList.add("hidden");
    activeGenerationToken += 1;
    clearAnswerStorage();

    if (!question) {
        answerElement.innerHTML = '<textarea readonly placeholder="Please enter a question."></textarea>';
        return;
    }

    answerElement.innerHTML = '';
    referencesElement.innerHTML = '';
    if (googleOutputElement) googleOutputElement.innerHTML = '';
    if (googleReferencesElement) googleReferencesElement.innerHTML = '';

    // Remove any existing similar suggestions
    const similarCard = document.getElementById('similar-suggestions');
    if (similarCard) {
        similarCard.classList.add('hidden');
        similarCard.innerHTML = '';
        try { similarCard.style.display = 'none'; } catch (e) {}
    }

    // Hide recent questions row on submit
    const recent = document.getElementById('recent-questions');
    if (recent) {
        recent.classList.add('hidden');
    }

    // If chat history is enabled, try similar-question suggestions first
    const chatHistoryEnabled = (window.env && window.env.USER_FLOW && window.env.USER_FLOW.chat_history && window.env.USER_FLOW.chat_history.visible) || false;
    if (chatHistoryEnabled) {
        const suggestions = await fetchSimilarQuestions(question, 0.8, 3);
        if (suggestions.length > 0) {
            renderSimilarSuggestions(suggestions, question);
        }
    }

    // **Fallback: Show Search Strategy Selection (PMID, PDF, PubMed)**
    displaySearchStrategy(question);
});

async function fetchRecentQuestions(limit = 3, first = true) {
    try {
        const res = await fetch(`${baseURL}/history_recent?limit=${limit}&first=${first ? 'true' : 'false'}`);
        if (!res.ok) return [];
        const data = await res.json();
        return Array.isArray(data.items) ? data.items : [];
    } catch (e) {
        console.error('Failed to fetch recent history', e);
        return [];
    }
}

async function renderRecentQuestions() {
    const container = document.getElementById('recent-questions');
    if (!container) return;
    const items = await fetchRecentQuestions(3, true);
    if (!items.length) {
        container.classList.add('hidden');
        return;
    }
    container.classList.remove('hidden');
    container.innerHTML = '';
    items.forEach((item, idx) => {
        const chip = document.createElement('button');
        chip.type = 'button';
        chip.className = 'recent-question-chip';
        chip.textContent = item.input_text || `Previous Question ${idx+1}`;
        chip.title = 'Click to view the saved answer';
        chip.addEventListener('click', () => {
            if (item && item.result) {
                try {
                    localStorage.setItem('generatedAnswer', JSON.stringify(item.result));
                    // Directly display the stored answer without re-generating
                    displayStoredAnswer(item.input_text || '');
                } catch (e) { console.error('Error loading historical answer', e); }
            }
        });
        container.appendChild(chip);
    });
}

function renderGoogleNewsSection(answerPayload) {
    const googleSection = document.getElementById('google-news-results');
    const googleOutputElement = document.getElementById('google-output');
    const googleReferencesElement = document.getElementById('google-references');

    if (!googleSection || !googleOutputElement || !googleReferencesElement) {
        return;
    }

    const googleMainContent = String(
        answerPayload?.googleMainContent || 'No Google News supplemental articles matched the selected recency window.'
    ).trim();

    googleSection.classList.remove('hidden');
    googleSection.style.display = 'block';
    const googleCitations = Array.isArray(answerPayload?.googleCitationsObj) ? answerPayload.googleCitationsObj : [];
    const googleNeedsPlaceholder = /no relevant articles|not enough information|no articles were available|no configured sources matched|no google news supplemental articles matched/i.test(googleMainContent);
    googleOutputElement.innerHTML = renderContentWithVisuals(
        decodeHTML(formatText(googleMainContent)),
        googleCitations,
        {
            emptyState: googleNeedsPlaceholder,
            featuredArticle: answerPayload?.googleFeaturedArticleImage || null,
        }
    );

    const googleReferencesContent = String(
        answerPayload?.googleReferencesContent || localStorage.getItem('googleNewsReferencesContent') || 'No Google News references to show for this run.'
    ).trim();
    const googleReferenceObject = safeParseStoredArray(localStorage.getItem('googleReferenceObject'), 'google reference data');
    const formattedGoogleReferences = formatReferencesFromData(
        googleReferenceObject,
        googleReferencesContent,
        'Google News References:',
        'google'
    );

    if (window.referenceSection && window.referenceSection.visible) {
        googleReferencesElement.classList.remove('hidden');
        googleReferencesElement.style.display = 'block';
        googleReferencesElement.innerHTML = decodeHTML(formattedGoogleReferences);
    } else {
        googleReferencesElement.classList.add('hidden');
        googleReferencesElement.style.display = 'none';
        googleReferencesElement.innerHTML = '';
    }
}

async function displayStoredAnswer(questionText) {
    try {
        // Ensure results container is visible
        const resultsElement = document.getElementById('results');
        const answerElement = document.getElementById('output');
        const referencesElement = document.getElementById('references');
        const generatePdfButton = document.getElementById('generate-pdf-button');

        // Remove any hidden state enforced via CSS and show results
        resultsElement.classList.remove('hidden');
        resultsElement.style.display = 'flex';

        if (questionText) {
            const questionInput = document.getElementById('question');
            if (questionInput) {
                questionInput.value = questionText;
            }
            setAnswerQuestionContext(questionText);
        }

        // Leverage getAnswer to parse and prepare localStorage artifacts from stored answer
        const answerPayload = await getAnswer(questionText || '');

        if (answerPayload && answerPayload.mainContent) {
            const formattedAnswer = formatText(answerPayload.mainContent);
            const formattedReferences = formatReferences();
            const citations = Array.isArray(answerPayload.citationsObj) ? answerPayload.citationsObj : [];
            const needsPlaceholder = /no relevant articles|not enough information|no articles were available|no configured sources matched/i.test(answerPayload.mainContent || '');
            answerElement.innerHTML = renderContentWithVisuals(
                decodeHTML(formattedAnswer),
                citations,
                {
                    emptyState: needsPlaceholder,
                    featuredArticle: answerPayload?.featuredArticleImage || null,
                }
            );

            if (window.referenceSection && window.referenceSection.visible) {
                referencesElement.classList.remove('hidden');
                referencesElement.style.display = 'block';
                referencesElement.innerHTML = decodeHTML(formattedReferences);
            } else {
                referencesElement.style.display = 'none';
                referencesElement.innerHTML = '';
            }

            renderGoogleNewsSection(answerPayload);
            renderTimingMetrics(answerPayload);
            generatePdfButton.classList.remove('hidden');
        } else {
            answerElement.innerHTML = '<textarea readonly>No stored answer found.</textarea>';
            renderTimingMetrics(null);
        }
    } catch (e) {
        console.error('Error displaying stored answer', e);
        renderTimingMetrics(null);
    }
}

async function fetchSimilarQuestions(query, threshold = 0.7, limit = 3) {
    try {
        const res = await fetch(`${baseURL}/similar_questions?` + new URLSearchParams({ query, threshold, limit }).toString());
        if (!res.ok) return [];
        const data = await res.json();
        return Array.isArray(data.items) ? data.items : [];
    } catch (e) {
        console.error('Failed to fetch similar questions', e);
        return [];
    }
}

function renderSimilarSuggestions(items, originalQuestion) {
    const card = document.getElementById('similar-suggestions');
    if (!card) return;

    // Build strict block layout with inline styles to override any conflicting CSS
    const btnBaseStyle = 'display:block !important;width:600px;max-width:90%;margin:8px auto;text-align:center;white-space:normal;word-break:break-word;overflow-wrap:anywhere;border-radius:999px;padding:12px 18px;font-size:14px;cursor:pointer;';
    const chipStyle = `${btnBaseStyle}background:linear-gradient(180deg,#f8f9fa,#eef2f7);border:1px solid #dfe3e8;color:#333;`;
    const genStyle = `${btnBaseStyle}background:linear-gradient(135deg,#007bff 0%,#0056b3 100%);border:none;color:#fff;text-align:center;`;

    const chips = items.slice(0, 3).map((it, idx) => {
        const label = (it.input_text || `Similar Question ${idx+1}`).replace(/\n/g, ' ').trim();
        return `<button type="button" data-idx="${idx}" title="Show saved answer" style="${chipStyle}">${label}</button>`;
    }).join('');

    const generateBtn = `<button type="button" id="proceed-generate" style="${genStyle}">Continue to language/source options</button>`;

    // Ensure container is block and stacked
    card.style.cssText = 'width:80%;max-width:800px;margin:16px auto 0 auto;display:block !important;';
    card.innerHTML = `${chips}${generateBtn}`;
    card.classList.remove('hidden');

    // Wire chips (each acts as show)
    const chipButtons = card.querySelectorAll('button[data-idx]');
    chipButtons.forEach((btn) => {
        const i = parseInt(btn.getAttribute('data-idx'));
        btn.addEventListener('click', () => {
            const chosen = items[i];
            if (chosen && chosen.result) {
                try {
                    localStorage.setItem('generatedAnswer', JSON.stringify(chosen.result));
                    card.classList.add('hidden');
                    card.innerHTML = '';
                    displayStoredAnswer(chosen.input_text || '');
                } catch (e) { console.error('Error displaying chosen similar answer', e); }
            }
        });
    });

    // Proceed to generate flow
    const proceed = document.getElementById('proceed-generate');
    if (proceed) proceed.addEventListener('click', () => {
        card.classList.add('hidden');
        card.innerHTML = '';
        displaySearchStrategy(originalQuestion);
    });
}

/**
 * Show search strategy selection (PMID, PDF, PubMed)
 */
function displaySearchStrategy(question) {
    // Remove existing search strategy container if any
    const existingContainer = document.getElementById('search-strategy-container');
    if (existingContainer) existingContainer.remove();

    // Create search strategy container directly
    const searchStrategyContainer = document.createElement('div');
    searchStrategyContainer.id = 'search-strategy-container';
    searchStrategyContainer.className = 'search-strategy-container';

    // Use the generateSearchStrategyHTML function from user_flow.js
    searchStrategyContainer.innerHTML = window.generateSearchStrategyHTML(question);

    document.getElementById('container').appendChild(searchStrategyContainer);

    // Set up event listeners using the function from user_flow.js
    window.setupSearchStrategyEventListeners(question);
    searchStrategyContainer.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

function getUserFlowStrategyById(strategyId) {
    const configured = Array.isArray(window.searchStrategies)
        ? window.searchStrategies
        : window.env?.USER_FLOW?.searchStrategies;
    if (!Array.isArray(configured)) return null;
    return configured.find((strategy) => String(strategy?.id || '').trim() === String(strategyId || '').trim()) || null;
}

function getDefaultRecencyRange() {
    const recencyStrategy = getUserFlowStrategyById('news-recency-days');
    const configuredMin = Number.isFinite(Number(recencyStrategy?.defaultValue))
        ? Math.max(0, Math.round(Number(recencyStrategy.defaultValue)))
        : 0;
    const configuredMax = Number.isFinite(Number(recencyStrategy?.defaultMaxValue))
        ? Math.max(configuredMin, Math.round(Number(recencyStrategy.defaultMaxValue)))
        : (Number.isFinite(Number(recencyStrategy?.max)) ? Math.max(configuredMin, Math.round(Number(recencyStrategy.max))) : 7);
    return {
        min: configuredMin,
        max: configuredMax
    };
}

function getDefaultRecencyDays() {
    return getDefaultRecencyRange().max;
}

function getDefaultReadershipRange() {
    const readershipStrategy = getUserFlowStrategyById('readership-min-daily');
    const configuredMin = Math.max(0, Number.parseInt(String(readershipStrategy?.defaultValue || ''), 10) || 50000);
    const configuredMaxBound = Math.max(
        configuredMin,
        Number.parseInt(String(readershipStrategy?.max || ''), 10) || 20000000
    );
    const configuredMax = Math.max(
        configuredMin,
        Number.parseInt(String(readershipStrategy?.defaultMaxValue || ''), 10) || configuredMaxBound
    );
    return {
        min: configuredMin,
        max: configuredMax
    };
}


/**
 * Process the query after selecting the search strategy
 */
async function handleProcessQuery(question) {
    if (isProcessingQuery) {
        return;
    }
    isProcessingQuery = true;
    // Hide search strategy selection
    document.getElementById('search-strategy-container').style.display = 'none';

    // Show results section
    const resultsElement = document.getElementById('results');
    resultsElement.classList.remove('hidden');
    resultsElement.style.display = 'flex';

    const answerElement = document.getElementById('output');
    const referencesElement = document.getElementById('references');
    const googleResultsElement = document.getElementById('google-news-results');
    renderTimingMetrics(null);
    const hintElement = document.querySelector('.hint');

    // Show loading message
    answerElement.innerHTML = `<textarea readonly placeholder="Answer will load here, please wait. This may take a minute..."></textarea>`;
    if (window.referenceSection.visible) {
        referencesElement.classList.remove('hidden');
        referencesElement.style.display = 'block';
        referencesElement.innerHTML = `<textarea readonly placeholder="References will appear here..."></textarea>`;
    } else {
        referencesElement.classList.add('hidden');
        referencesElement.style.display = 'none';
        referencesElement.innerHTML = '';
    }
    if (googleResultsElement) {
        googleResultsElement.classList.add('hidden');
        googleResultsElement.style.display = 'none';
    }
    try {
        // Check if the question is valid
        const checkValid = await check_valid(question);
        if (checkValid["response"] !== "good") {
            answerElement.innerText = checkValid["response"];
            return;
        }

        // Get selected search strategies using the function from user_flow.js
        const selectedStrategies = window.getSelectedSearchStrategies();
        
        // Extract values from selected strategies
        const uploadArticles = selectedStrategies['upload-articles']?.selected || false;
        const insertPMIDs = selectedStrategies['insert-pmids']?.selected || false;
        const searchPubmed = selectedStrategies['search-pubmed']?.selected || false;
        const sourceLanguageSelection = selectedStrategies['source-language']?.value;
        const sourceLanguages = Array.isArray(sourceLanguageSelection) && sourceLanguageSelection.length > 0
            ? sourceLanguageSelection
            : [String(sourceLanguageSelection || 'english')];
        const factuality = selectedStrategies['factuality']?.value || 'high_or_very_high';
        const presentationLanguage = selectedStrategies['presentation-language']?.value || 'default';
        const defaultRecencyRange = getDefaultRecencyRange();
        const recencyStrategy = selectedStrategies['news-recency-days'];
        const recencyRangeValue = recencyStrategy?.value;
        const recencyDaysMin = recencyStrategy?.selected
            ? (
                recencyRangeValue && typeof recencyRangeValue === 'object'
                    ? (Number.parseInt(String(recencyRangeValue.min || defaultRecencyRange.min), 10) || defaultRecencyRange.min)
                    : (Number.parseInt(String(recencyRangeValue || defaultRecencyRange.min), 10) || defaultRecencyRange.min)
            )
            : defaultRecencyRange.min;
        const recencyDaysMax = recencyStrategy?.selected
            ? (
                recencyRangeValue && typeof recencyRangeValue === 'object'
                    ? (Number.parseInt(String(recencyRangeValue.max || defaultRecencyRange.max), 10) || defaultRecencyRange.max)
                    : defaultRecencyRange.max
            )
            : defaultRecencyRange.max;
        const defaultReadershipRange = getDefaultReadershipRange();
        const readershipStrategy = selectedStrategies['readership-min-daily'];
        const readershipRangeValue = readershipStrategy?.value;
        const readershipMinDaily = readershipStrategy?.selected
            ? (
                readershipRangeValue && typeof readershipRangeValue === 'object'
                    ? (Number.parseInt(String(readershipRangeValue.min || defaultReadershipRange.min), 10) || defaultReadershipRange.min)
                    : (Number.parseInt(String(readershipRangeValue || defaultReadershipRange.min), 10) || defaultReadershipRange.min)
            )
            : defaultReadershipRange.min;
        const readershipMaxDaily = readershipStrategy?.selected
            ? (
                readershipRangeValue && typeof readershipRangeValue === 'object'
                    ? (Number.parseInt(String(readershipRangeValue.max || defaultReadershipRange.max), 10) || defaultReadershipRange.max)
                    : defaultReadershipRange.max
            )
            : defaultReadershipRange.max;
        const pmids = insertPMIDs ? selectedStrategies['insert-pmids'].value.split(';').map(pmid => pmid.trim()) : [];
        const pdfFiles = uploadArticles ? selectedStrategies['upload-articles'].files || [] : [];

        // Run the generation process
        await runGeneration(
            question,
            uploadArticles,
            insertPMIDs,
            searchPubmed,
            pmids,
            pdfFiles,
            sourceLanguages,
            factuality,
            presentationLanguage,
            recencyDaysMax,
            recencyDaysMin,
            recencyDaysMax,
            readershipMinDaily,
            readershipMaxDaily
        );

        // Fetch the answer
        const answerPayload = await getAnswer(question);

        if (answerPayload && answerPayload.mainContent) {

            // **Update the UI with the answer**
            resultsElement.classList.remove('hidden');
            resultsElement.style.display = 'flex';
            const formattedAnswer = formatText(answerPayload.mainContent);
            const formattedReferences = formatReferences();
            const citations = Array.isArray(answerPayload.citationsObj) ? answerPayload.citationsObj : [];
            const needsPlaceholder = /no relevant articles|not enough information|no articles were available|no configured sources matched/i.test(answerPayload.mainContent || '');
            answerElement.innerHTML = renderContentWithVisuals(
                decodeHTML(formattedAnswer),
                citations,
                {
                    emptyState: needsPlaceholder,
                    featuredArticle: answerPayload?.featuredArticleImage || null,
                }
            );
            
            // Show/hide references based on referenceSection.visible setting
            if (window.referenceSection.visible) {
                referencesElement.classList.remove('hidden');
                referencesElement.style.display = 'block';
                referencesElement.innerHTML = decodeHTML(formattedReferences);
            } else {
                referencesElement.classList.add('hidden');
                referencesElement.style.display = 'none';
                referencesElement.innerHTML = '';
            }

            renderGoogleNewsSection(answerPayload);
            renderTimingMetrics(answerPayload);
            
            // Ensure PDF button appears
            const generatePdfButton = document.getElementById('generate-pdf-button');
            generatePdfButton.classList.remove("hidden");

        } else {
            answerElement.innerHTML = `<textarea readonly>Sorry, we couldn't retrieve an answer at this time.</textarea>`;
            renderTimingMetrics(null);
        }

    } catch (error) {
        console.error("Error processing query:", error);
        const errorMessage = String(error?.message || error || '');
        const isBackendOffline =
            /Failed to fetch|NetworkError|ERR_CONNECTION_REFUSED|Load failed/i.test(errorMessage);
        if (isBackendOffline) {
            answerElement.innerHTML = `<textarea readonly>Backend is offline. Start backend at http://127.0.0.1:8000 and try again.</textarea>`;
        } else {
            answerElement.innerHTML = `<textarea readonly>Error generating the answer. Please try again.</textarea>`;
        }
        renderTimingMetrics(null);
    } finally {
        isProcessingQuery = false;
    }
}



document.getElementById('generate-pdf-button').addEventListener('click', async(event) => {
    const button = event.target;
    const originalHTML = button.innerHTML;
    
    try {
        // Trigger download animation
        button.classList.add('downloading');
        
        // Show loading state
        button.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating PDF...';
        button.disabled = true;
        button.style.backgroundColor = '#ccc';
        
        // Generate the PDF
        generatePDF();
        
        // Reset button after a short delay
        setTimeout(() => {
            button.innerHTML = originalHTML;
            button.disabled = false;
            button.style.backgroundColor = '';
            button.classList.remove('downloading');
        }, 2000);
        
    } catch (error) {
        console.error('Error in PDF generation:', error);
        button.innerHTML = '<i class="fas fa-exclamation-triangle"></i> Error - Try Again';
        button.style.backgroundColor = '#dc3545';
        
        // Reset button after 3 seconds
        setTimeout(() => {
            button.innerHTML = originalHTML;
            button.disabled = false;
            button.style.backgroundColor = '';
            button.classList.remove('downloading');
        }, 3000);
    }
});

// Event listener for the enter key on the input field
document.getElementById('question').addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
        const submitBtn = document.getElementById('submit');
        const hasText = (event.target.value || '').trim().length > 0;
        if (!hasText || submitBtn.disabled) {
            event.preventDefault();
            return;
        }
        event.preventDefault();
        submitBtn.click();
    }
});

// Resize functionality for answer and references sections
let isResizing = false;
let startY = 0;
let startHeight = 0;
let minHeight = 200; // Minimum height for the sections
let maxHeight = 800; // Maximum height for the sections

function initializeResizeHandle() {
    const resizeHandle = document.getElementById('resize-handle');
    const output = document.getElementById('output');
    const references = document.getElementById('references');
    const siteLogo = document.getElementById('site-logo');
    
    if (!resizeHandle || !output || !references) return;
    
    // Set initial height
    const initialHeight = 600;
    output.style.height = `${initialHeight}px`;
    references.style.height = `${initialHeight}px`;
    
    resizeHandle.addEventListener('mousedown', function(e) {
        isResizing = true;
        startY = e.clientY;
        startHeight = parseInt(output.style.height) || initialHeight;
        
        // Reset container height to allow proper expansion
        const container = document.getElementById('container');
        if (container) {
            container.style.minHeight = 'calc(100vh - 40px)';
        }
        
        document.body.style.cursor = 'ns-resize';
        document.body.style.userSelect = 'none';
        
        e.preventDefault();
    });
    
    document.addEventListener('mousemove', function(e) {
        if (!isResizing) return;
        
        const deltaY = e.clientY - startY; // Positive because dragging down increases height
        let newHeight = startHeight + deltaY;
        
        // Constrain height within limits
        newHeight = Math.max(minHeight, Math.min(maxHeight, newHeight));
        
        // Update both sections
        output.style.height = `${newHeight}px`;
        references.style.height = `${newHeight}px`;
        
        // Ensure the page expands to accommodate the larger content
        const container = document.getElementById('container');
        if (container) {
            // Calculate the new minimum height needed
            const currentHeight = Math.max(newHeight, 600); // Use the new height or minimum
            const additionalHeight = currentHeight - 600; // Extra height beyond default
            container.style.minHeight = `calc(100vh + ${additionalHeight}px)`;
        }
        
        // Handle logo visibility based on height - subtle big tech style
        if (siteLogo) {
            const logoRect = siteLogo.getBoundingClientRect();
            const resultsRect = document.getElementById('results').getBoundingClientRect();
            
            // Subtle opacity changes for smooth blending
            if (resultsRect.top - logoRect.bottom < 50) {
                siteLogo.style.opacity = '0.2';
                siteLogo.style.transform = 'scale(0.95)';
            } else if (resultsRect.top - logoRect.bottom < 100) {
                siteLogo.style.opacity = '0.4';
                siteLogo.style.transform = 'scale(0.98)';
            } else {
                siteLogo.style.opacity = '0.85'; // Back to default subtle opacity
                siteLogo.style.transform = 'scale(1)';
            }
        }
    });
    
    document.addEventListener('mouseup', function() {
        if (isResizing) {
            isResizing = false;
            document.body.style.cursor = '';
            document.body.style.userSelect = '';
        }
    });
    
    // Prevent text selection while dragging
    resizeHandle.addEventListener('selectstart', function(e) {
        e.preventDefault();
    });
}

/**
 * Handles smooth page transitions for navigation links
 */
function handleNavigationTransition(event) {
    const link = event.currentTarget;
    const href = link.getAttribute('href');
    
    // Only handle internal links
    if (href && (href.endsWith('.html') || href === 'index.html' || href === '/')) {
        event.preventDefault();
        
        // Add loading animation to the clicked link
        link.classList.add('nav-loading');
        
        // Add fade out effect to current page
        document.body.classList.add('page-exit');
        
        // Navigate after fade out completes
        setTimeout(() => {
            window.location.href = href;
        }, 300);
    }
}

/**
 * Initialize page transition effects
 */
function initializePageTransitions() {
    // Add transition class to body on page load
    document.body.classList.add('page-transition');
    
    // Remove transition class after page loads
    setTimeout(() => {
        document.body.classList.add('loaded');
    }, 100);
    
    // Add click handlers to navigation links
    const navLinks = document.querySelectorAll('.toolbar a');
    navLinks.forEach(link => {
        link.addEventListener('click', handleNavigationTransition);
    });
}

/**
 * Check for missing modules and display warning banner
 */
async function checkMissingModules() {
    try {
        const response = await fetch(`${baseURL}/check_missing_modules`, {
            method: 'GET',
            headers: {
                'Accept': 'application/json',
            },
            mode: 'cors'
        });

        if (!response.ok) {
            // If endpoint fails, hide warning (backend might not be running)
            hideMissingModulesWarning();
            return;
        }

        const result = await response.json();
        const warningEl = document.getElementById('missing-modules-warning');
        const detailsEl = document.getElementById('warning-details');
        const closeBtn = document.getElementById('close-warning');

        if (!warningEl || !detailsEl || !closeBtn) {
            return; // Elements not found
        }

        // Get all warnings (modules + API keys)
        const allWarnings = result.warnings || {};
        
        // Check if user has dismissed warnings
        const dismissedWarnings = JSON.parse(localStorage.getItem('dismissedWarnings') || '[]');
        const currentWarningKeys = Object.keys(allWarnings);
        
        // Clear dismissed warnings that are no longer present (they've been fixed)
        const stillDismissed = dismissedWarnings.filter(key => currentWarningKeys.includes(key));
        if (stillDismissed.length !== dismissedWarnings.length) {
            localStorage.setItem('dismissedWarnings', JSON.stringify(stillDismissed));
        }
        
        // Filter out dismissed warnings
        const activeWarnings = {};
        for (const [key, value] of Object.entries(allWarnings)) {
            if (!stillDismissed.includes(key)) {
                activeWarnings[key] = value;
            }
        }

        if (Object.keys(activeWarnings).length === 0) {
            hideMissingModulesWarning();
            return;
        }

        // Build warning message in clean format
        let warningHTML = '';
        const warningEntries = Object.entries(activeWarnings);
        for (let i = 0; i < warningEntries.length; i++) {
            const [warningKey, warningInfo] = warningEntries[i];
            const description = warningInfo.description || warningKey;
            const solution = warningInfo.solution || '';
            
            if (warningInfo.type === 'missing_module') {
                // Extract module name from solution (pip install <module>)
                const moduleMatch = solution.match(/pip install (.+)/);
                const moduleName = moduleMatch ? moduleMatch[1] : warningKey.replace('module_', '');
                warningHTML += `${description}: Missing module <code>${moduleName}</code>. Install with: <code>${solution}</code>`;
            } else if (warningInfo.type === 'missing_api_key') {
                warningHTML += `${description}: ${warningInfo.message}. ${solution}`;
            } else {
                warningHTML += `${description}: ${warningInfo.message || ''}`;
            }
            
            if (i < warningEntries.length - 1) {
                warningHTML += '<br>';
            }
        }

        detailsEl.innerHTML = warningHTML;
        warningEl.classList.remove('hidden');
        document.body.classList.add('warning-visible');

        // Add close button handler
        closeBtn.onclick = function() {
            // Store dismissed warnings in localStorage
            const allWarningKeys = Object.keys(result.warnings || {});
            localStorage.setItem('dismissedWarnings', JSON.stringify(allWarningKeys));
            hideMissingModulesWarning();
        };

    } catch (error) {
        console.error('Error checking for missing modules:', error);
        // Hide warning on error (backend might not be available)
        hideMissingModulesWarning();
    }
}

/**
 * Hide the missing modules warning banner
 */
function hideMissingModulesWarning() {
    const warningEl = document.getElementById('missing-modules-warning');
    if (warningEl) {
        warningEl.classList.add('hidden');
        document.body.classList.remove('warning-visible');
    }
}

document.addEventListener('DOMContentLoaded', function() {
    const questionInput = document.getElementById('question');
    const submitButton = document.getElementById('submit');
    const exampleQuestions = document.querySelectorAll('.example-question');
    
    // Initialize resize handle
    initializeResizeHandle();
    
    // Update glass element colors based on background
    updateGlassElementColors();
    
    // Initialize page transitions
    initializePageTransitions();

    // Initialize submit button disabled state and keep it in sync with input
    const updateSubmitState = () => {
        const hasText = (questionInput.value || '').trim().length > 0;
        submitButton.disabled = !hasText;
        submitButton.style.opacity = hasText ? '1' : '0.6';
        submitButton.style.cursor = hasText ? 'pointer' : 'not-allowed';
        // Use custom tooltip because native title doesn't show on disabled buttons
        submitButton.setAttribute('aria-disabled', (!hasText).toString());
        if (hasText) hideTooltip();
    };
    updateSubmitState();
    questionInput.addEventListener('input', updateSubmitState);

    // Lightweight custom tooltip for disabled submit hover (works even when disabled)
    let tooltipEl = null;
    function ensureTooltip() {
        if (tooltipEl) return tooltipEl;
        tooltipEl = document.createElement('div');
        tooltipEl.id = 'submit-tooltip';
        tooltipEl.style.position = 'fixed';
        tooltipEl.style.background = 'rgba(0,0,0,0.85)';
        tooltipEl.style.color = '#fff';
        tooltipEl.style.padding = '6px 10px';
        tooltipEl.style.borderRadius = '6px';
        tooltipEl.style.fontSize = '12px';
        tooltipEl.style.pointerEvents = 'none';
        tooltipEl.style.zIndex = '9999';
        tooltipEl.style.whiteSpace = 'nowrap';
        tooltipEl.style.display = 'none';
        document.body.appendChild(tooltipEl);
        return tooltipEl;
    }
    function showTooltip(message) {
        const el = ensureTooltip();
        el.textContent = message;
        const rect = submitButton.getBoundingClientRect();
        const top = rect.top - 8; // above button
        const left = rect.left + rect.width / 2;
        el.style.display = 'block';
        el.style.transform = 'translate(-50%, -100%)';
        el.style.top = `${top}px`;
        el.style.left = `${left}px`;
    }
    function hideTooltip() {
        if (tooltipEl) tooltipEl.style.display = 'none';
    }
    const submitWrapper = submitButton.parentElement || submitButton;
    submitWrapper.addEventListener('mouseenter', () => {
        const hasText = (questionInput.value || '').trim().length > 0;
        if (!hasText) showTooltip('Please type to search');
    });
    submitWrapper.addEventListener('mouseleave', hideTooltip);
    submitWrapper.addEventListener('focusin', () => {
        const hasText = (questionInput.value || '').trim().length > 0;
        if (!hasText) showTooltip('Please type to search');
    });
    submitWrapper.addEventListener('focusout', hideTooltip);

    exampleQuestions.forEach(question => {
        question.addEventListener('click', function() {
            questionInput.value = this.textContent;
            updateSubmitState();
            submitButton.click();
        });
    });

    // Load recent questions if chat history is enabled
    try {
        const chatHistoryEnabled = (window.env && window.env.USER_FLOW && window.env.USER_FLOW.chat_history && window.env.USER_FLOW.chat_history.visible) || false;
        if (chatHistoryEnabled) {
            renderRecentQuestions();
        }
    } catch (e) { console.warn('Could not determine chat history setting', e); }

    // Check for missing modules and display warning
    checkMissingModules();
    
    // Check for missing modules periodically (every 30 seconds)
    setInterval(checkMissingModules, 30000);
});


/* TODO: Add facts to the website
// const facts = [
//     "Did you know that the average person should consume 2,000 calories per day?",
//     "Did you know that the average person should consume 2,000 calories per day?",
//     "Did you know that the average person should consume 2,000 calories per day?",
//     "Did you know that the average person should consume 2,000 calories per day?",
    
// ]
*/
