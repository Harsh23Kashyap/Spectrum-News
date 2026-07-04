from user_search_apis import collect_articles

queries = ["OpenAI", "Apple", "climate change"]
arts = collect_articles(queries, article_counter=10)

print("count:", len(arts))
for a in arts[:5]:
    print("-", a.get("source"), "|", a.get("publishedAt"), "|", a.get("title"))
