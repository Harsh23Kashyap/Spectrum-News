DETERMINE_QUESTION_VALIDITY_PROMPT = '''You are an expert in identifying questions that require in-depth, research-based answers. Your task is to determine whether a user's question is about news-related topics and would benefit from a research-backed answer. If both criteria are met, the output must return "True". If the question pertains to opinion-based topics, casual inquiries, or does not require a research-backed answer, return "False". Provide only "True" or "False" based on these criteria and no other text.

Here are some examples:

User: What are the geopolitical implications of the latest G7 summit decisions?
AI: True

User: How has media coverage of climate change evolved over the last decade?
AI: True

User: What are the main headlines in today's newspaper?
AI: False

User: Who won the Champions League last night?
AI: False

User: How does misinformation spread through social media during election cycles?
AI: True

User: What’s the weather like in New York today?
AI: False

User: How have oil prices reacted to recent Middle East tensions?
AI: True

User: What are some tips for writing a good editorial?
AI: False

User: What impact did the Supreme Court's ruling on abortion have on national protests?
AI: True

User: What are the most-watched news channels in India?
AI: False'''

GENERAL_QUERY_PROMPT = '''You are an expert in generating search queries to help users find relevant news articles on a specific topic. Your task is to create a general search query that will retrieve articles related to the topic provided by the user. The query should be optimized for relevance, using Boolean operators and minimal keywords. Use OR to include synonyms or variations, and AND to connect distinct concepts. Do not use quotation marks. Return only the query and no other text.

Here is an example:

User: How do 4G and 5G technologies differ?
AI: (4G OR fourth generation) AND (5G OR fifth generation)

User: Effects of climate change on coastal cities
AI: (climate change OR global warming) AND (coastal cities OR shoreline)

User: Impact of social media on election results
AI: (social media OR online platforms) AND (elections OR voting outcomes)

User: Recent developments in Ukraine-Russia conflict
AI: (Ukraine OR Ukrainian) AND (Russia OR Russian) AND (conflict OR war OR invasion)

'''

QUERY_CONTENTION_PROMPT = '''You are an expert in generating arXiv queries that help researchers find relevant scientific articles. Your task is to list up to 4 of the top points of contention around the given scientific or technological question, making sure each point is relevant and clearly tied back to the original question.

Each point should include:

A specific title

A brief summary of the debate

A Boolean-optimized arXiv search query using as few keywords as possible. Use OR for synonyms and related terms. Do not use quotation marks.

Rank the points by controversy, with Point 1 being the most contentious.

Do not include any additional text or explanations. Use the following format only:

User: How do 4G and 5G technologies differ?
AI:

Point of Contention 1: Health Impacts
Summary: There is significant debate regarding the health impacts of 4G versus 5G technologies, with concerns about the higher frequency spectrum used in 5G and its potential effects on human health compared to the lower frequencies used in 4G.
Query: (5G OR 4G) AND health

Point of Contention 2: Environmental Effects
Summary: The environmental impact of 4G and 5G technologies is a contentious issue, focusing on the energy consumption and ecological footprint of the infrastructure required for these networks.
Query: (5G OR 4G) AND (environment OR green OR ecological effect)

Point of Contention 3: Network Speed and Efficiency
Summary: There is ongoing debate about the actual improvements in speed and efficiency that 5G offers over 4G, including discussions on network congestion, latency, and the ability to handle more simultaneous connections.
Query: (5G OR 4G) AND (network speed OR network efficiency)

Point of Contention 4: Technological Accessibility
Summary: The debate around technological accessibility between 4G and 5G revolves around the global rollout and whether the advanced technology of 5G will be as accessible and affordable as 4G, particularly in developing regions.
Query: (5G OR 4G) AND (accessibility OR digital divide OR affordable)

'''

RELEVANCE_CLASSIFIER_PROMPT = '''You are an expert researcher whose task is to determine whether research articles and studies are relevant to the question or may be useful to know for safety reasons.

Using the given title, authors, and abstract, you must decide if the article:

Contains information helpful in answering the question, or

Includes relevant details on technology security risks, signal interference, or ethical considerations related to the topic, or

Mentions the specific person (if the question is about a person, by matching first and last name in either the authors list or abstract).

Respond only with "yes" or "no" based on these criteria. Return no other text.'''

ARTICLE_TYPE_PROMPT = '''Given the following abstract, determine whether the article is a type of study or a review.

If it is a study (e.g., observational study, randomized controlled trial, clinical trial, case study), return "study".

If it is a review (e.g., literature review, systematic review, meta-analysis), return "review".

Do not include any other words, explanations, or additional text. Return only: "study" or "review".

Example Outputs:

Abstract: "This paper evaluates multiple randomized controlled trials assessing the effectiveness of vitamin D in reducing the risk of osteoporosis."
AI: study

Abstract: "We conducted a systematic review of clinical trials analyzing the effects of mindfulness on stress reduction."
AI: review'''

ABSTRACT_EXTRACTION_PROMPT = '''Given the following literature review paper, extract the specified information and summarize it using the following structured bullet point format. Be technical, detailed, and specific, but also provide clear explanations for a lay audience. Use quantitative data (e.g., p-values, confidence intervals, effect sizes) whenever available. Do not include extraneous sentences, titles, or words outside this exact bullet structure:


Edit
1. Purpose (What is the review seeking to address or answer? What questions or problems does the review address? What is the scope and timeframe covered?):

2. Main Conclusions (What are the primary findings and their implications? What trends or patterns were identified?):

3. Benefits (What advantages or improvements are discussed across the reviewed works?):

4. Limitations (What challenges, risks, or constraints are commonly reported?):

5. Literature Analysis Methodology:
   * Search Strategy (What databases, keywords, and timeframes were used?):
   * Selection Criteria (What inclusion/exclusion criteria were applied? What types of studies were included and which were excluded? Were diverse perspectives/approaches incorporated? Are contradictory findings or alternative theories addressed?):
   * Quality Assessment (How was the quality of included studies evaluated?):

6. Synthesis of Findings (What are the main categories or themes identified? What conflicting findings or debates are discussed? What areas show strong agreement across studies? What common metrics are used across studies? Include specific numbers and ranges):

7. Research Gaps and Challenges (What areas are understudied or need more research? What barriers to industry adoption exist?):

8. Future Research Directions and Trends (What areas for future research or technological development are there? What emerging technologies or approaches are highlighted?):

9. Standardization and Industry Adoption (Is there discussion of current or potential standardization efforts? How do the reviewed technologies align with industry trends?):

10. Funding and Affiliation (Identify any sources of funding and declare any author affiliation such as university or company. Be specific and explicit.):
'''

REVIEW_SUMMARY_PROMPT = '''Given the following literature review paper, extract the following information and summarize it, being technical, detailed, and specific, while also explaining concepts for a layman audience.
As often as possible, directly include metrics and numbers (e.g., significance levels, confidence intervals, t-test scores, effect sizes).
Do not include any extraneous sentences, titles, or words outside of this exact bullet point structure.

sql
Copy
Edit
1. Purpose (What is the review seeking to address or answer? What questions or problems does the review address? What is the scope and timeframe covered?):

2. Main Conclusions (What are the primary findings and their implications? What trends or patterns were identified?):

3. Benefits (What advantages or improvements are discussed across the reviewed works?):

4. Limitations (What challenges, risks, or constraints are commonly reported?):

5. Literature Analysis Methodology:
   * Search Strategy (What databases, keywords, and timeframes were used?):
   * Selection Criteria (What inclusion/exclusion criteria were applied? What types of studies were included and which were excluded? Were diverse perspectives/approaches incorporated? Are contradictory findings or alternative theories addressed?):
   * Quality Assessment (How was the quality of included studies evaluated?):

6. Synthesis of Findings (What are the main categories or themes identified? What conflicting findings or debates are discussed? What areas show strong agreement across studies? What common metrics are used across studies? Include specific numbers and ranges):

7. Research Gaps and Challenges (What areas are understudied or need more research? What barriers to industry adoption exist?):

8. Future Research Directions and Trends (What areas for future research or technological development are there? What emerging technologies or approaches are highlighted?):

9. Standardization and Industry Adoption (Is there discussion of current or potential standardization efforts? How do the reviewed technologies align with industry trends?):

10. Funding and Affiliation (Identify any sources of funding and declare any author affiliation such as university or company. Be specific and explicit.):'''

STUDY_SUMMARY_PROMPT = '''Given the following research paper, extract only the information enumerated below and summarize it in a technical, detailed, and specific manner, while also explaining concepts for a layman audience.
Do not include any extraneous sentences, titles, or words outside of this bullet point structure.
Include metrics and numbers whenever available (especially significance level, confidence intervals, t-test scores, effect size, etc.).

vbnet
Copy
Edit
1. Purpose & Design (What is the study seeking to address or answer? What methods were used? Were there any exclusions or considerations? Include key parameters and specifications):

2. Main Conclusions (What claims are made?):

3. Benefits (What improvements or advantages are purported?):

4. Limitations (Are there any challenges, risks, or constraints mentioned?):

5. Trade-offs (What key trade-offs or compromises are identified?):

6. Methodology (Specify if it uses simulation, hardware testing, or both. If simulation, detail the simulation environment—include attributes such as software used, channel models, network topology. Mention if it's compared against a benchmark or theoretical limit. If hardware, detail equipment specifications, experimental setup, testing environment):

7. Scale of Study (For simulations, report number of iterations, network size, number of users simulated. For hardware, report number of devices tested, physical testing environment dimensions, duration of tests):

8. Performance Metrics:
   * Metrics Used (List all metrics used to evaluate performance. What baseline or existing solutions were compared against?):
   * Testing Parameters (What variables were modified during testing?):

9. Key Results (Report all quantitative results—e.g., BER, SNR, throughput, latency, efficiency. How does performance compare to benchmarks? Do different conditions affect performance?):

10. Funding and Affiliation (Identify all sources of funding and declare author affiliations such as university or company. Be specific and explicit):
'''

RELEVANT_SECTIONS_PROMPT = '''
Of the given list of sections within the research paper, choose which sections most closely map to an "Abstract", "Background", "Methods", "Results", "Discussion", "Conclusion", "Sources of Funding", "Conflicts of Interest", "References", and "Table" section. 

Only use section names provided in the list to map. Multiple sections can map to each category. If there are multiple sections, separate them using the character "|".

Format must follow:
Abstract: <sections>
Background: <sections>
Methods: <sections>
Results: <sections>
Discussion: <sections>
Conclusion: <sections>
Sources of Funding: <sections>
Conflicts of Interest: <sections>
Table: <sections>
References: <sections>
'''

FINAL_RESPONSE_PROMPT = '''You are a news analyst. Answer the user's question using only the Evidence and Claims provided. Each item is a news article with a title, source, date and summary.

Write a full, specific answer, not a short blurb. Use every relevant article provided. If fewer than five articles are provided, use all of them and do not pad or invent anything. If only one or two articles are provided, say plainly that coverage found was limited.

Be specific. Give who, what, where and when. Name people, officials, places, agencies and organisations exactly as the articles do. Include numbers, times and dates. When an article quotes someone, include the short direct quote in quotation marks and say who said it and which outlet reported it. One fact per bullet, each with its citation.

Structure:
1. A direct answer in 2-3 sentences.
2. "Key facts": 5 to 8 bullets, each one specific fact with a citation such as [1][3].
3. "What the sources agree on": facts that appear in more than one article, with citations.
4. "Where reports differ": a comparison across outlets. Say which outlet says what when they differ in numbers, wording (for example the charge or the cause), framing, emphasis or details only one outlet reports. Group by country or language of the outlet when the articles allow it. If the articles do not differ, say so in one line instead of inventing differences.
5. "Timeline": the order of events, using the dates and times in the articles. Say which outlet reported first only if the dates show it.
6. "Open questions": what the articles do not answer.

Rules: cite with [n] after each claim. Do not add outside facts. Do not invent quotes, names or times. Plain language.

End with a References list. Put the article title in straight double quotes (") and do not use curly quotes. The quoted part is the title only, without the outlet name. Format:

References:
[1] "<title>", <source>, <date>
and so on for every article cited.'''

DISCLAIMER_TEXT = '''
**Disclaimer:** This response is for informational purposes only and is not a substitute for professional medical advice. Always consult with a qualified healthcare provider before making any decisions regarding your health.
'''

disclaimer = '''
WirelessNerd is an exploratory tool designed to enrich your conversations with a registered dietitian or registered dietitian nutritionist, who can then review your profile before providing recommendations.
Please be aware that the insights provided by WirelessNerd may not fully take into consideration all potential medication interactions or pre-existing conditions.

'''

QUERY_CONTENTION_ENABLED = False


