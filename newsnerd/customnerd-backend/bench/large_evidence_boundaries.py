"""1000-article synthetic stress example, zero network/model calls."""
import sys
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import evidence_quality as eq
import citation_links as links
import answer_critic as critic
now=datetime(2026,10,11,tzinfo=timezone.utc)
articles=[]
for i in range(500):
    articles.append(dict(title=f'Faroe fishing quota development {10000+i}',summary='Faroe fishing quota review',source=f'Outlet{i%10}',url=f'https://fox.com/articles/{i}',published='2026-10-10T00:00:00Z'))
for i in range(500):
    articles.append(dict(title=f'Faroe fishing quota future story {20000+i}',summary='Faroe fishing quota',source='Future',url=f'https://example.com/articles/{i}',published='2099-01-01T00:00:00Z'))
kept,rejected=eq.assess(articles,'Faroe fishing quota',now=now)
print('1000 articles:',len(kept),'kept;',len(rejected),'future-dated rejected')
urls=['http://127.0.0.1/admin','http://[::1]/news','https://user:pass@example.com/story','http://localhost/news']*250
print('1000 unsafe citation targets accepted:',sum(links.article_candidate(u) for u in urls))
arts=[dict(title='Quota',source='A',summary='Quota is 100 tonnes.'),dict(title='Uncited',source='B',summary='900 tonnes. "We will double output next year."')]
answer='Quota is 900 tonnes [1]. "We will double output next year." [1]. '+('Context for human review. '*30)
print('Uncited quote/quantity:',sorted(x['code'] for x in critic.check(answer,arts,dict(verify=['quotes','numbers']),min_outlets=1)))
