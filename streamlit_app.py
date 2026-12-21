import base64
import os
os.environ["HF_HUB_DISABLE_XET"]="1"
os.environ["HF_HUB_DOWNLOAD_TIMEOUT"]="90"
from pathlib import Path
from threading import Lock
import streamlit as st
from streamlit.components.v1 import declare_component

st.set_page_config(page_title='Lens',layout='wide',initial_sidebar_state='collapsed')
# The component owns the viewport and scrolling, including modal dialogs.
st.markdown("""
<style>
[data-testid="stHeader"], [data-testid="stToolbar"], #MainMenu, footer,
[data-testid="stElementContainer"]:has([data-testid="stMarkdown"]) {display:none!important}
[data-testid="stMainBlockContainer"], .block-container {
    max-width:none!important;width:100%!important;padding:0!important;margin:0!important;
}
[data-testid="stVerticalBlock"] {gap:0!important}
iframe[title$="lens"] {
    display:block;width:100%!important;height:100vh!important;height:100dvh!important;
    border:0!important;
}
[data-testid="stAppViewContainer"],[data-testid="stMain"] {background:#071d30}
</style>
""", unsafe_allow_html=True)
root=Path(__file__).parent
component=declare_component('lens',path=str(root/'web'))

@st.cache_resource
def shared_lock():
    return Lock()

def respond(req):
    route=req['path']
    data=req['body']
    if route=='/example':
        return {k:(root/'data'/('test.'+v)).read_text(encoding='utf8').splitlines()[0] for k,v in [('text','source'),('ref','target')]}
    if route=='/scan':
        from scanner import scan
        if len(data)>20971520:raise ValueError('File too large.')
        if req['mode'] in ('hand','rx') and not all((root/'models/handwriting'/name).is_file() for name in ('config.json','preprocessor_config.json','tokenizer_config.json','special_tokens_map.json','sentencepiece.bpe.model','pytorch_model.bin')):
            from setup_handwriting import snapshot_download
            snapshot_download('microsoft/trocr-small-handwritten',local_dir=root/'models/handwriting',
                              revision='b4648cfa171985a6745f37ddd637e98c0da958ac',max_workers=2,
                              allow_patterns=['*.json','*.model','pytorch_model.bin'])
        return scan(base64.b64decode(data,validate=True),int(req['page']),req['mode'])
    from engine import analyze,audit,verify
    if route=='/analyze':return analyze(data['text'],data['pct'],data.get('ref',''))
    if route=='/audit':return audit(data['text'],data['draft'])
    if route=='/check':return verify(data['claim'],data['source'])
    raise ValueError('Unknown request.')

reply=st.session_state.get('reply',{})
req=component(reply=reply,key='lens')
if req and req['id']!=reply.get('id'):
    try:
        with shared_lock():
            result=respond(req)
    except ValueError as e:
        result={'error':str(e)}
    except Exception as exc:
        import traceback
        traceback.print_tb(exc.__traceback__)
        print(type(exc).__name__,flush=True)
        result={'error':f'Processing failed ({type(exc).__name__}). Try again or check server logs.'}
    st.session_state.reply={'id':req['id'],'data':result}
    st.rerun()
