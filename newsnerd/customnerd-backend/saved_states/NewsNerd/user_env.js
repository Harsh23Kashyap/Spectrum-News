window.env = {
    "FRONTEND_FLOW": {
        "SITE_NAME": "News Nerds",
        "SITE_LOGO": "assets/customnerd_logo.png",
        "LOGO_NAME": "",
        "SITE_ICON": "📰",
        "SITE_TAGLINE": "We answer your news related questions",
        "DISCLAIMER": "Everything on this website is for educational purposes only.<u><b> Always watch news</b></u>",
        "QUESTION_PLACEHOLDER": "Enter your news-related question here....",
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
                "visible": true,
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
                "label": "Readership Range",
                "tooltip": "Keep sources with daily visits greater than or equal to this value",
                "type": "range",
                "visible": true,
                "defaultChecked": true,
                "defaultValue": 50000,
                "min": 0,
                "max": 20000000,
                "ticks": [
                    0,
                    50000,
                    100000,
                    250000,
                    500000,
                    1000000,
                    2000000,
                    5000000,
                    10000000,
                    20000000
                ]
            },
            {
                "id": "factuality",
                "label": "Source Factuality",
                "tooltip": "Choose factuality tier for source selection",
                "type": "select",
                "visible": true,
                "defaultChecked": true,
                "defaultValue": "high_or_very_high",
                "options": [
                    {
                        "value": "high_or_very_high",
                        "label": "Default (High + Very High)"
                    },
                    {
                        "value": "very_high",
                        "label": "Very High"
                    },
                    {
                        "value": "high",
                        "label": "High"
                    },
                    {
                        "value": "low",
                        "label": "Low"
                    },
                    {
                        "value": "very_low",
                        "label": "Very Low"
                    },
                    {
                        "value": "mixed",
                        "label": "Mixed"
                    },
                    {
                        "value": "unknown",
                        "label": "Unknown"
                    }
                ]
            },
            {
                "id": "news-recency-days",
                "label": "Recency Window",
                "tooltip": "Limit search recency (default is last 7 days)",
                "type": "select",
                "visible": true,
                "defaultChecked": true,
                "defaultValue": "7",
                "options": [
                    {
                        "value": "1",
                        "label": "Last 24 hours"
                    },
                    {
                        "value": "3",
                        "label": "Last 3 days"
                    },
                    {
                        "value": "7",
                        "label": "Last 7 days (Default)"
                    },
                    {
                        "value": "14",
                        "label": "Last 14 days"
                    },
                    {
                        "value": "30",
                        "label": "Last 30 days"
                    }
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
