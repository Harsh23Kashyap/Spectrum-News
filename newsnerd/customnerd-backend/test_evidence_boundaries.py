from datetime import datetime, timezone
import pytest
import citation_links as links
import evidence_quality as eq
import answer_critic as critic

@pytest.mark.parametrize('url',['http://127.0.0.1/admin','http://[::1]/a','https://user:pass@example.com/article','http://localhost/news','https://news.google.com.evil.invalid/article'])
def test_unsafe_citation_rejected(url):
    assert not links.article_candidate(url)

def test_malformed_resolved_link_does_not_crash():
    payload={'resolved_source_url':'http://[bad/article'}
    assert links.apply(payload,'https://publisher.example/article')['url']=='https://publisher.example/article'

def test_future_evidence_rejected():
    a={'title':'Faroe fishing quota agreement','summary':'Faroe fishing quota','url':'https://example.com/a','published':'2099-01-01T00:00:00Z'}
    kept,rejected=eq.assess([a],'Faroe fishing quota',now=datetime(2026,10,11,tzinfo=timezone.utc))
    assert not kept and 'future' in rejected[0]['reason']

def test_domain_substring_not_a_ban():
    a={'title':'Faroe fishing quota agreement','summary':'Faroe fishing quota','url':'https://fox.com/article'}
    assert eq.assess([a],'Faroe fishing quota')[0]==[a]

def test_cited_only_numbers_and_quotes():
    arts=[{'title':'Faroe quota','source':'A','summary':'The quota is 100 tonnes.'},
          {'title':'Different development','source':'B','summary':'The budget is 900 tonnes. "We will double output next year."'}]
    answer='The quota is 900 tonnes [1]. "We will double output next year." [1]. '+('Context for human review. '*30)
    codes={x['code'] for x in critic.check(answer,arts,{'verify':['numbers','quotes']},min_outlets=1)}
    assert 'unsupported_number' in codes and 'unverified_quote' in codes

def test_citation_ids_not_treated_as_claim_numbers():
    arts=[{'title':'Story','source':'A','summary':'No quantities reported.'} for _ in range(123)]
    answer='No quantities were reported [123]. '+('Context for human review. '*30)
    assert 'unsupported_number' not in {x['code'] for x in critic.check(answer,arts,{'verify':['numbers']},min_outlets=1)}

def test_missing_source_not_counted_as_outlet():
    arts=[{'title':'Story','summary':'text'},{'title':'Story 2','source':'A','summary':'text'}]
    answer='Evidence [1] [2]. '+('Context for human review. '*30)
    assert 'thin_outlets' in {x['code'] for x in critic.check(answer,arts,{},min_outlets=2)}
