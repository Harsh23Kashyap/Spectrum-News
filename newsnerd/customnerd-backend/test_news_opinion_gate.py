"""Regression: event reports must not treat explicitly marked commentary as independent news."""
import main

def article(title, url, **extras):
    return {'title':title, 'url':url, 'content_access':'full_text', **extras}

straight = article('Canada pledges aid', 'https://www.cbc.ca/news/politics/carney-aid')
editorial = article('Overweight and weak: On the UN', 'https://www.thehindu.com/opinion/editorial/overweight-and-weak/article.ece')
commentary = article('Opinion: The UN debate', 'https://example.org/world/un-debate')
explicit = article('The UN debate', 'https://example.org/world/un-debate', article_type='commentary')
kept, withheld = main._filter_explicit_opinion_for_event_query([straight, editorial, commentary, explicit], 'What happened at the United Nations General Assembly?')
assert kept == [straight] and withheld == 3, (kept, withheld)
kept, withheld = main._filter_explicit_opinion_for_event_query([straight, editorial], 'What did The Hindu editorial argue?')
assert kept == [straight, editorial] and withheld == 0
assert not main._is_explicit_opinion_article(article('Analysis of climate law', 'https://example.org/news/climate-law'))
print('explicit opinion event gate PASS')
