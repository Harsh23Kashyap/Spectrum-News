import helper_functions as h
real=h._retryable_openai_call
def f(*args,**kwargs):
 print('MESSAGES',repr(kwargs['messages']))
 result=real(*args,**kwargs);print('RAW_RESULT',repr(result));return result
h._retryable_openai_call=f
print('RESULT',h.relevance_classifier({'title':'Canada pledges aid for Palestine at United Nations General Assembly','abstract':'Canada announced funding during the assembly.','source':'CBC News'},'What are the latest developments in the United Nations General Assembly?'))
