from helper_functions import _retryable_openai_call
prompts=[
 'Decide if this article is topically relevant to the question, not whether it alone gives a complete answer. If it reports a concrete event, speech, pledge, or fact check at the General Assembly, answer yes. Respond only yes or no.',
 "Is this article useful for answering the user's question about current General Assembly developments? Answer only yes or no."
]
for p in prompts:
 r=_retryable_openai_call(messages=[{'role':'system','content':p},{'role':'user','content':'Question: What are the latest developments in the United Nations General Assembly? Article: Canada pledges significant support for Palestine at the United Nations General Assembly. Canada announced funding at the assembly.'}],temperature=0)
 print(repr(r))
