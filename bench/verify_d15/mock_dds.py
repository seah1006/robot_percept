import json,sys,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
MODE={'m':'ok'};LOG=[]
class H(BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def _send(s,code,obj):
        b=json.dumps(obj).encode() if not isinstance(obj,bytes) else obj
        s.send_response(code);s.send_header('Content-Type','application/json');s.send_header('Content-Length',str(len(b)));s.end_headers();s.wfile.write(b)
    def do_POST(s):
        n=int(s.headers.get('Content-Length',0));body=s.rfile.read(n)
        LOG.append(('POST',s.path,dict(s.headers),json.loads(body)))
        m=MODE['m']
        if m=='401':return s._send(401,{})
        if m=='429':return s._send(429,{})
        if m=='retry':return s._send(200,{'code':202001,'msg':'retry'})
        if m=='garbage':return s._send(200,b'not json')
        if m=='hang':
            import time;time.sleep(30);return
        s._send(200,{'code':0,'data':{'task_uuid':'abc123'}})
    def do_GET(s):
        LOG.append(('GET',s.path,dict(s.headers),None));m=MODE['m']
        if m=='failed':return s._send(200,{'code':0,'data':{'status':'failed','error':'boom'}})
        if m=='badres':return s._send(200,{'code':0,'data':{'status':'success','result':{'objects':[{'bbox':[5,5,1,1],'score':.9,'category':'cup'}]}}})
        if m=='running_forever':return s._send(200,{'code':0,'data':{'status':'running'}})
        if m=='tokenleak':return s._send(200,{'code':0,'data':{'status':'success','result':{'objects':[{'bbox':[1,1,50,50],'score':.9,'category':'DUMMYTOKEN123'}]}}})
        s._send(200,{'code':0,'data':{'status':'success','result':{'objects':[{'bbox':[351,177,416,284],'score':.88,'category':'mustard bottle'},{'bbox':[300,200,380,300],'score':.7,'category':'bottle'}]}}})
def start(port=0):
    srv=ThreadingHTTPServer(('127.0.0.1',port),H);threading.Thread(target=srv.serve_forever,daemon=True).start();return srv
if __name__=='__main__':
    srv=start(int(sys.argv[1]));MODE['m']=sys.argv[2] if len(sys.argv)>2 else 'ok';print('mock',srv.server_port,flush=True)
    import time
    while 1:time.sleep(1)
