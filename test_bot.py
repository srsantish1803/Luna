import os,tempfile
tmp=tempfile.TemporaryDirectory()
a,b='51911111111','51922222222'
os.environ.update(DATA_DIR=tmp.name,WEBHOOK_SECRET='x'*40,EVOLUTION_INSTANCE='demo',EVOLUTION_URL='https://example.org',ALLOWED_NUMBERS=a+','+b,GEMINI_API_KEY='test',EVOLUTION_API_KEY='test')
import bot
calls=[]
def fake(url,headers,data):
    calls.append(bot.json.loads(bot.json.dumps(data)))
    return {'candidates':[{'content':bot.turn('model','abrazo')}]}
bot.post=fake
def send(phone,id,msg='hola',domain='s.whatsapp.net',own=False):
    bot.receive(dict(instance='demo',event='messages.upsert',data=dict(key=dict(id=id,remoteJid=phone+'@'+domain,fromMe=own),message=dict(conversation=msg))))
send(a,'0',domain='g.us')
send(a,'1',own=True)
send('51900000000','2')
assert not bot.process()
send(a,'3')
send(a,'3')
assert bot.process() and not bot.process()
assert 'Luna' in calls[-1]['text']
send(b,'4')
bot.process()
assert len(calls[-2]['contents'])==1
send(a,'5')
bot.process()
assert len(calls[-2]['contents'])==3
send(a,'6','/olvidar')
bot.process()
assert bot.db().execute('select phone from chats').fetchall()==[(b,)]
print('OK')
