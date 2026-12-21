from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Lock,Timer
import webbrowser,sys,json,traceback
from engine import analyze,verify,audit,ROOT
from rank import dataset
lock=Lock()
sample,reference=dataset('test')[0]

class App(BaseHTTPRequestHandler):
    def answer(self,data,code=200,mime='application/json'):
        if isinstance(data,dict):data=json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path=='/example':return self.answer(dict(text=sample,ref=reference))
        if self.path=='/favicon.ico':
            svg=b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36"><rect width="36" height="36" rx="11" fill="#146452"/><circle cx="16" cy="16" r="9" fill="none" stroke="white" stroke-width="2.3"/><path d="M23 23l6 6M16 11v10M11 16h10" stroke="white" stroke-width="2.3"/></svg>'
            return self.answer(svg,mime='image/svg+xml')
        mime={'/':'text/html','/app.js':'text/javascript','/style.css':'text/css'}
        if self.path not in mime:return self.answer(b'',404,'text/plain')
        page=(ROOT/'web'/(self.path[1:] or 'index.html')).read_bytes()
        if self.path=='/':
            page=page.replace(b'<script src="./bridge.js"></script>',b'').replace(b'Cloud demo',b'Runs locally').replace(b'on the server. Use synthetic samples only.',b'on your device.')
        if self.path=='/app.js':
            page=page.replace(b'cloudFetch(',b'fetch(')
        self.answer(page,mime=mime[self.path])

    def do_POST(self):
        try:
            if self.path=='/scan':
                from scanner import scan
                if self.headers.get_content_type()!='application/octet-stream':return self.answer({},415)
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=15728640:return self.answer(dict(error='File limit is 15 MB.'),413)
                data=self.rfile.read(size)
                with lock:
                    result=scan(data,int(self.headers.get('X-Page','1')),self.headers.get('X-Mode'))
                return self.answer(result)
            if self.headers.get_content_type()!='application/json':return self.answer({},415)
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=450000:return self.answer({},413)
            d=json.loads(self.rfile.read(size))
            if not isinstance(d,dict):raise ValueError('Expected an object.')
            if self.path=='/analyze':
                with lock:out=analyze(d['text'],d['pct'],d.get('ref',''))
            elif self.path=='/audit':out=audit(d['text'],d['draft'])
            elif self.path=='/check':out=verify(d['claim'],d['source'])
            else:return self.answer({},404)
            self.answer(out)
        except (KeyError,TypeError,AttributeError,ValueError) as e:
            self.answer(dict(error=str(e)),400)
        except Exception:
            traceback.print_exc()
            self.answer(dict(error='Processing failed. Check the terminal.'),500)

if __name__=='__main__':
    port=8765
    if '--port' in sys.argv:
        i=sys.argv.index('--port')
        if i+1>=len(sys.argv):sys.exit('Usage: python app.py [--port PORT] [--no-browser]')
        port=int(sys.argv[i+1])
    try:server=ThreadingHTTPServer(('127.0.0.1',port),App)
    except OSError as e:sys.exit(f'Could not start Major Project on 127.0.0.1:{port}: {e}')
    url=f'http://127.0.0.1:{port}'
    print('Major Project ready at',url,flush=True)
    if '--no-browser' not in sys.argv:Timer(.5,webbrowser.open,args=[url]).start()
    try:server.serve_forever()
    except KeyboardInterrupt:server.server_close()
