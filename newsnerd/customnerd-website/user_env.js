window.env = {
    "FRONTEND_FLOW": {
        "SITE_NAME": "News Nerds",
        "SITE_LOGO": "assets/customnerd_logo.png",
        "LOGO_NAME": "",
        "SITE_ICON": "📰",
        "SITE_TAGLINE": "We answer your news related questions",
        "DISCLAIMER": "Everything on this website is for educational purposes only.<u><b> Always watch news</b></u>",
        "QUESTION_PLACEHOLDER": "Ask anything about today's news…",
        "STYLES": {
            "BACKGROUND_COLOR": "#e9e2e2",
            "FONT_FAMILY": "'Nunito', sans-serif",
            "SUBMIT_BUTTON_BG": "#007bff"
        },
        "API_URL": ""
    },
    "USER_FLOW": {
        "searchStrategies": [
            {
                "id": "upload-articles",
                "label": "Include articles from your computer",
                "tooltip": "Only accepts PDF file formats.",
                "type": "file-upload",
                "visible": false,
                "defaultChecked": false
            },
            {
                "id": "insert-pmids",
                "label": "Serach using PMIDs",
                "tooltip": "Enter PMIDs separated by semicolons",
                "type": "text-input",
                "visible": false,
                "defaultChecked": false
            },
            {
                "id": "search-pubmed",
                "label": "Search using News Articles",
                "tooltip": "Automatically search for relevant news articles",
                "type": "checkbox",
                "visible": false,
                "defaultChecked": true
            },
            {
                "id": "source-language",
                "label": "Source Language",
                "tooltip": "Select one or more source languages for article retrieval (factuality decides exact sources)",
                "type": "multi-select",
                "visible": true,
                "defaultChecked": true,
                "defaultValue": [
                    "english"
                ],
                "options": [
                    {
                        "value": "english",
                        "label": "English"
                    },
                    {
                        "value": "spanish",
                        "label": "Spanish"
                    },
                    {
                        "value": "french",
                        "label": "French"
                    },
                    {
                        "value": "german",
                        "label": "German"
                    },
                    {
                        "value": "dutch",
                        "label": "Dutch"
                    },
                    {
                        "value": "portuguese",
                        "label": "Portuguese"
                    },
                    {
                        "value": "ukrainian",
                        "label": "Ukrainian"
                    },
                    {
                        "value": "russian",
                        "label": "Russian"
                    },
                    {
                        "value": "romanian",
                        "label": "Romanian"
                    },
                    {
                        "value": "italian",
                        "label": "Italian"
                    },
                    {
                        "value": "turkish",
                        "label": "Turkish"
                    },
                    {
                        "value": "chinese",
                        "label": "Chinese"
                    },
                    {
                        "value": "korean",
                        "label": "Korean"
                    },
                    {
                        "value": "hindi",
                        "label": "Hindi"
                    }
                ]
            },
            {
                "id": "readership-min-daily",
                "label": "Audience Size",
                "tooltip": "Keep sources with daily visits greater than or equal to this value",
                "type": "select",
                "visible": true,
                "defaultChecked": true,
                "defaultValue": "global",
                "options": [
                    { "value": "local",    "label": "Local" },
                    { "value": "regional", "label": "Regional" },
                    { "value": "national", "label": "National" },
                    { "value": "global",   "label": "Global" },
                    { "value": "custom",   "label": "Custom" }
                ],
                "customOptions": [
                    { "value": "0_50000",        "label": "Local (0–50K)" },
                    { "value": "50000_250000",   "label": "Regional (50K–250K)" },
                    { "value": "250000_1000000", "label": "National (250K–1M)" },
                    { "value": "1000000_20000000","label": "Global (1M–20M)" }
                ]
            },
            {
                "id": "factuality",
                "label": "Reliability",
                "tooltip": "Choose factuality tier for source selection",
                "type": "select",
                "visible": true,
                "defaultChecked": true,
                "defaultValue": "recommended",
                "options": [
                    { "value": "recommended", "label": "Recommended" },
                    { "value": "strict",      "label": "Strict" },
                    { "value": "custom",      "label": "Custom" }
                ],
                "customOptions": [
                    { "value": "high_or_very_high", "label": "High + Very High" },
                    { "value": "very_high",         "label": "Very High" },
                    { "value": "high",              "label": "High" },
                    { "value": "low",               "label": "Low" },
                    { "value": "very_low",          "label": "Very Low" },
                    { "value": "mixed",             "label": "Mixed" },
                    { "value": "unknown",           "label": "Unknown" }
                ]
            },
            {
                "id": "news-recency-days",
                "label": "Freshness",
                "tooltip": "Choose a recency window in days (drag both ends)",
                "type": "range",
                "visible": true,
                "defaultChecked": true,
                "defaultValue": 0,
                "defaultMaxValue": 7,
                "min": 0,
                "max": 30,
                "ticks": [
                    0,
                    1,
                    3,
                    7,
                    14,
                    30
                ]
            },
            {
                "id": "presentation-language",
                "label": "Presentation Language",
                "tooltip": "Choose translation language for final presentation",
                "type": "select",
                "visible": true,
                "defaultChecked": true,
                "defaultValue": "default",
                "options": [
                    {
                        "value": "default",
                        "label": "Default (English)"
                    },
                    {
                        "value": "english",
                        "label": "English"
                    },
                    {
                        "value": "spanish",
                        "label": "Spanish"
                    },
                    {
                        "value": "french",
                        "label": "French"
                    },
                    {
                        "value": "german",
                        "label": "German"
                    },
                    {
                        "value": "dutch",
                        "label": "Dutch"
                    },
                    {
                        "value": "portuguese",
                        "label": "Portuguese"
                    },
                    {
                        "value": "ukrainian",
                        "label": "Ukrainian"
                    },
                    {
                        "value": "russian",
                        "label": "Russian"
                    },
                    {
                        "value": "romanian",
                        "label": "Romanian"
                    },
                    {
                        "value": "italian",
                        "label": "Italian"
                    },
                    {
                        "value": "turkish",
                        "label": "Turkish"
                    },
                    {
                        "value": "chinese",
                        "label": "Chinese"
                    },
                    {
                        "value": "korean",
                        "label": "Korean"
                    },
                    {
                        "value": "hindi",
                        "label": "Hindi"
                    }
                ]
            }
        ],
        "chat_history": {
            "visible": false
        },
        "query_cleaning": {
            "visible": false
        },
        "reference_section": {
            "visible": true
        }
    }
};
