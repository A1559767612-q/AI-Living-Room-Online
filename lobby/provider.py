"""Fixed endpoints shared by the player terminal and explicitly opted-in seat models."""
import http.client
import json
import re
from security import require
from lobby.protocol import text

PROVIDERS={'openai':('api.openai.com','/v1/chat/completions'),
           'deepseek':('api.deepseek.com','/chat/completions')}


def generate(provider,model,key,prompt,*,timeout=45,max_chars=4000):
    host,path=PROVIDERS[provider]
    require(re.fullmatch(r'[a-zA-Z0-9_.:-]{1,100}',model),'模型名无效')
    require(re.fullmatch(r'[!-~]{1,512}',key),'密钥格式无效')
    payload=dict(model=model,messages=[dict(role='user',content=text(prompt,max_chars))])
    payload['max_completion_tokens' if provider=='openai' else 'max_tokens']=512
    conn=http.client.HTTPSConnection(host,timeout=timeout)
    try:
        conn.request('POST',path,json.dumps(payload).encode(),
                     {'Authorization':'Bearer '+key,'Content-Type':'application/json'})
        response=conn.getresponse()
        require(response.status==200,'请求失败，不自动重试')
        data=json.loads(response.read(262144))
        answer=text(data['choices'][0]['message']['content'],1200)
        require(key not in answer,'输出已拦截')
        return answer
    finally:
        conn.close()
