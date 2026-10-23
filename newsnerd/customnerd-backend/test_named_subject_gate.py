"""The live source feed must reflect the query-fit gate, not raw feed noise."""
import main


def item(title, desc=''):
    return {'title_original': title, 'description_original': desc, 'publishedAt': '2026-09-26T10:00:00Z'}


xi = 'What was announced during Xi Jinping visit to the United States this week?'
plan = main._build_adaptive_retrieval_plan(xi, 1)
accepted, stats = main._fast_prefilter_articles([
    item('Reuters: Xi Jinping and US agree to AI dialogue'),
    item('United States baseball finals announced during weekend visit'),
    item('Xi Jinping visit to Washington prompts trade talks'),
], xi, plan)
titles = [a['title_original'] for a in accepted]
assert len(titles) == 2, (titles, stats)
assert all(('Xi' in t or 'Jinping' in t) for t in titles)

climate = 'What did the UN climate summit agree on this week?'
plan = main._build_adaptive_retrieval_plan(climate, 1)
accepted, stats = main._fast_prefilter_articles([
    item('UN climate summit agreement on emissions this week'),
    item('This week in sports: climate of change in the locker room'),
], climate, plan)
assert any('UN climate summit' in a['title_original'] for a in accepted), accepted
print('xi named-subject gate and climate positive recall PASS')
