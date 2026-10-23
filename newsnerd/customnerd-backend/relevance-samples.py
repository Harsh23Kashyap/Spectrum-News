from helper_functions import _retryable_openai_call
from openai_prompts import RELEVANCE_CLASSIFIER_PROMPT
q='What are the latest developments in the United Nations General Assembly?'
articles=['Title: Canada pledges aid for Palestine at United Nations General Assembly\nPublisher: CBC News\nArticle text: Canada announced funding during the assembly.','Title: Leaders gather at the UN General Assembly to debate conflicts and climate change\nPublisher: Reuters\nArticle text: Leaders discussed climate financing and ceasefire proposals at the assembly.']
for a in articles:
 for p in [RELEVANCE_CLASSIFIER_PROMPT,'Does the article discuss an event that occurred at the UN General Assembly, relevant to the question? Reply yes or no.']:
  r=_retryable_openai_call(messages=[{'role':'system','content':p},{'role':'user','content':f'Question: {q}\nArticle: {a}'}],temperature=0)
  print(repr(r),a.splitlines()[0], 'P',p[:25])
