import main

a = {"source": {"name":"Reuters"}, "title_original":"China, US agree to AI dialogue", "url":"https://reuters.com/a"}
b = {"source": {"name":"Reuters"}, "title_original":"China, US agree to AI dialogue", "url":"https://reuters.com/b"}
c = {"source": {"name":"CBC News"}, "title_original":"China, US agree to AI dialogue", "url":"https://cbc.ca/a"}
d = {"source": {"name":"Reuters"}, "title_original":"Another story", "url":"https://reuters.com/c"}
assert main._dedupe_article_variants([a,b,c,d]) == [a,c,d]
assert main._dedupe_article_variants([a,dict(a)]) == [a]
print("publisher/title variant dedupe PASS")
