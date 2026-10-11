# NewsNerd: three follow-up changes

1. Citation candidates reject literal private/non-global IPs, localhost, userinfo and deceptive Google-News host prefixes. Malformed resolved candidate retains valid original feed target.
2. Evidence gate rejects publication dates over one day in the future and uses domain-label boundaries rather than substring bans, so fox.com does not match x.com.
3. Critic verifies quotes/quantities against cited articles only, excludes citation indices from quantities and excludes missing outlet labels from diversity.

Examples: python bench/large_evidence_boundaries.py from backend directory. Targeted42pass; attempted52suite47pass/5missing-pandas import failures. These are lexical checks, not semantic fact-checks or per-sentence citation verification. URL screening does not resolve DNS or make fetching an SSRF-safe sandbox. No live model, network or accuracy benchmark.

All measured examples are offline and synthetic. No deploy/merge/release. Backend changes only, no screenshot claims.

## Regression before

```text
FFFFF.FFFFF                                                              [100%]
=================================== FAILURES ===================================
____________ test_unsafe_citation_rejected[http://127.0.0.1/admin] _____________
test_evidence_boundaries.py:9: in test_unsafe_citation_rejected
    assert not links.article_candidate(url)
E   AssertionError: assert not True
E    +  where True = <function article_candidate at 0x7fde3406e830>('http://127.0.0.1/admin')
E    +    where <function article_candidate at 0x7fde3406e830> = links.article_candidate
________________ test_unsafe_citation_rejected[http://[::1]/a] _________________
test_evidence_boundaries.py:9: in test_unsafe_citation_rejected
    assert not links.article_candidate(url)
E   AssertionError: assert not True
E    +  where True = <function article_candidate at 0x7fde3406e830>('http://[::1]/a')
E    +    where <function article_candidate at 0x7fde3406e830> = links.article_candidate
_____ test_unsafe_citation_rejected[https://user:pass@example.com/article] _____
test_evidence_boundaries.py:9: in test_unsafe_citation_rejected
    assert not links.article_candidate(url)
E   AssertionError: assert not True
E    +  where True = <function article_candidate at 0x7fde3406e830>('https://user:pass@example.com/article')
E    +    where <function article_candidate at 0x7fde3406e830> = links.article_candidate
_____________ test_unsafe_citation_rejected[http://localhost/news] _____________
test_evidence_boundaries.py:9: in test_unsafe_citation_rejected
    assert not links.article_candidate(url)
E   AssertionError: assert not True
E    +  where True = <function article_candidate at 0x7fde3406e830>('http://localhost/news')
E    +    where <function article_candidate at 0x7fde3406e830> = links.article_candidate
_ test_unsafe_citation_rejected[https://news.google.com.evil.invalid/article] __
test_evidence_boundaries.py:9: in test_unsafe_citation_rejected
    assert not links.article_candidate(url)
E   AssertionError: assert not True
E    +  where True = <function article_candidate at 0x7fde3406e830>('https://news.google.com.evil.invalid/article')
E    +    where <function article_candidate at 0x7fde3406e830> = links.article_candidate
________________________ test_future_evidence_rejected _________________________
test_evidence_boundaries.py:18: in test_future_evidence_rejected
    assert not kept and 'future' in rejected[0]['reason']
E   AssertionError: assert (not [{'title': 'Faroe fishing quota agreement', 'summary': 'Faroe fishing quota', 'url': 'https://example.com/a', 'published': '2099-01-01T00:00:00Z'}])
_______________________ test_domain_substring_not_a_ban ________________________
test_evidence_boundaries.py:22: in test_domain_substring_not_a_ban
    assert eq.assess([a],'Faroe fishing quota')[0]==[a]
E   AssertionError: assert [] == [{'title': 'F...com/article'}]
E     
E     Right contains one more item: {'title': 'Faroe fishing quota agreement', 'summary': 'Faroe fishing quota', 'url': 'https://fox.com/article'}
E     Use -v to get more diff
______________________ test_cited_only_numbers_and_quotes ______________________
test_evidence_boundaries.py:29: in test_cited_only_numbers_and_quotes
    assert 'unsupported_number' in codes and 'unverified_quote' in codes
E   AssertionError: assert ('unsupported_number' in set())
________________ test_citation_ids_not_treated_as_claim_numbers ________________
test_evidence_boundaries.py:34: in test_citation_ids_not_treated_as_claim_numbers
    assert 'unsupported_number' not in {x['code'] for x in critic.check(answer,arts,{'verify':['numbers']},min_outlets=1)}
E   AssertionError: assert 'unsupported_number' not in {'unsupported_number'}
__________________ test_missing_source_not_counted_as_outlet ___________________
test_evidence_boundaries.py:39: in test_missing_source_not_counted_as_outlet
    assert 'thin_outlets' in {x['code'] for x in critic.check(answer,arts,{},min_outlets=2)}
E   AssertionError: assert 'thin_outlets' in set()
=========================== short test summary info ============================
FAILED test_evidence_boundaries.py::test_unsafe_citation_rejected[http://127.0.0.1/admin]
FAILED test_evidence_boundaries.py::test_unsafe_citation_rejected[http://[::1]/a]
FAILED test_evidence_boundaries.py::test_unsafe_citation_rejected[https://user:pass@example.com/article]
FAILED test_evidence_boundaries.py::test_unsafe_citation_rejected[http://localhost/news]
FAILED test_evidence_boundaries.py::test_unsafe_citation_rejected[https://news.google.com.evil.invalid/article]
FAILED test_evidence_boundaries.py::test_future_evidence_rejected - Assertion...
FAILED test_evidence_boundaries.py::test_domain_substring_not_a_ban - Asserti...
FAILED test_evidence_boundaries.py::test_cited_only_numbers_and_quotes - Asse...
FAILED test_evidence_boundaries.py::test_citation_ids_not_treated_as_claim_numbers
FAILED test_evidence_boundaries.py::test_missing_source_not_counted_as_outlet
10 failed, 1 passed in 0.05s
```

## Regression after

```text
..........................................                               [100%]
42 passed in 0.15s
```

## Large example before

```text
1000 articles: 500 kept; 500 future-dated rejected
1000 unsafe citation targets accepted: 1000
Uncited quote/quantity: []
```

## Large example after

```text
1000 articles: 500 kept; 500 future-dated rejected
1000 unsafe citation targets accepted: 0
Uncited quote/quantity: ['unsupported_number', 'unverified_quote']
```
