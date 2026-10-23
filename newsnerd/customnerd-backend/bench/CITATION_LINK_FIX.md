# Citation-link regression fix

Root cause: RSS `<source url>` is publisher metadata, but citation assembly treated it as an already resolved article URL. Image enrichment could also replace citation targets using a separate title search without article verification.

With NEWSNERD_AGENTIC=1, citation assembly rejects publisher roots/index/home pages as article candidates and retains the original feed article link when resolution is unavailable. Thumbnail search no longer swaps the citation click target. Canonical redirects and title-search fallback also reject root pages. Existing non-root resolved article candidates are preserved; this is structural protection, not proof that every deep URL is the right article. Legacy OFF behavior is unchanged.

Six new tests,27 total relevant tests pass. The real citation helper was replayed against the selected HEAVY pools for Great Green Wall (3), Marinus (10), Gaza (12): zero publisher-homepage citation targets across25 citations, title ordering retained. Network/image lookup was mocked to isolate the mapping regression. No new model calls or full end-to-end run.

Unresolved Google News article links remain unresolved rather than being replaced by publisher homepages. This does not add a Google redirect decoder or claim successful publisher-article resolution. Other remaining defects include unrelated fallback citations and imperfect abstention detection.
