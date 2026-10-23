from helper_functions import _retryable_openai_call
from openai_prompts import RELEVANCE_CLASSIFIER_PROMPT
q='What are the latest developments in the United Nations General Assembly?'
articles=['FACT FOCUS: Claims in a United Nations General Assembly speech. AP checked claims made at the General Assembly.','Canada pledges aid for Palestine at United Nations General Assembly. Canada announced funding during the assembly.']
for a in articles:
 r=_retryable_openai_call(messages=[{'role':'system','content':RELEVANCE_CLASSIFIER_PROMPT},{'role':'user','content':f'Question: {q}\n\nArticle Content: {a}'}],temperature=0.1)
 print(repr(r))
