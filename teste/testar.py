"""Testes no navegador, sem internet e sem Supabase de verdade.
Uso:  pip install playwright && playwright install chromium
      python3 teste/testar.py
O arquivo fake.py simula as respostas do Supabase (login, tabelas e arquivos).
Para usar o Google Chrome instalado, defina CHROME=/caminho/do/chrome."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from fake import *
from playwright.sync_api import sync_playwright

CHROME = os.environ.get('CHROME')
CFG = "window.CADERNO_CONFIG={supabaseUrl:'https://fake.supabase.co',supabaseKey:'sb_publishable_teste'};"
FOTO = os.path.join(os.path.dirname(__file__), 'foto-teste.jpg')
falhas = []

def confere(nome, ok, extra=''):
    print(('OK   ' if ok else 'FALHOU ') + nome + (' ' + str(extra) if extra and not ok else ''))
    if not ok: falhas.append(nome)

def abrir(pw, BE=None, config=True):
    b = pw.chromium.launch(**({'executable_path': CHROME} if CHROME else {}), args=['--no-sandbox'])
    pg = b.new_context(viewport={'width': 400, 'height': 860}, service_workers='block').new_page()
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'WebSocket' not in m.text and '404' not in m.text else None)
    pg.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)))
    if config:
        pg.route('**/config.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=CFG))
        pg.route('https://fake.supabase.co/**', BE.handle)
    return b, pg, errs

def entrar(pg):
    pg.goto('http://127.0.0.1:8765/index.html'); pg.wait_for_selector('#gate', timeout=8000)
    pg.fill('#g-email', 'ana@exemplo.com'); pg.fill('#g-senha', 'segredo123'); pg.click('#gate button[type=submit]')
    pg.wait_for_selector('#gate', state='detached', timeout=8000); pg.wait_for_timeout(5000)

serve()
open(FOTO, 'wb').write(JPEG)
with sync_playwright() as pw:
    # 1. sem configuração: continua sendo a demonstração
    b, pg, errs = abrir(pw, config=False)
    pg.goto('http://127.0.0.1:8765/index.html'); pg.wait_for_timeout(3600)
    confere('demo: abre como demonstração', pg.inner_text('#sync') == 'Demonstração')
    confere('demo: sem login', pg.locator('#gate').count() == 0)
    confere('demo: sem erros', not errs, errs); b.close()

    # 2. editor: login, dados, foto, recarregar, sair
    BE = Backend(); b, pg, errs = abrir(pw, BE); entrar(pg)
    confere('editor: sincronizado', pg.inner_text('#sync') == 'Sincronizado')
    confere('editor: não semeia dados de exemplo', len(BE.docs) == 0 and 'Demonstração com dados' not in pg.inner_text('#root'))
    pg.get_by_text('Nova ordem').first.click(); pg.fill('#n-t', 'Visita teste')
    pg.locator('form .primary, form button[type=submit]').first.click(); pg.wait_for_timeout(1500)
    confere('editor: ordem gravada no servidor', any(k[0] == 'ordens' for k in BE.docs))
    pg.locator('input[type=file]').first.set_input_files(FOTO); pg.wait_for_timeout(2500)
    confere('editor: foto enviada ao armazenamento', len(BE.files) == 1)
    pg.reload(); pg.wait_for_timeout(5000)
    confere('editor: sessão e foto voltam após recarregar', pg.locator('#gate').count() == 0 and
            pg.eval_on_selector_all('#root img', "e=>e.some(i=>i.src.startsWith('blob:')&&i.naturalWidth>0)"))
    pg.goto('http://127.0.0.1:8765/index.html?v=2'); pg.wait_for_timeout(5000)
    pg.locator('#nav button').nth(3).click(); pg.get_by_text('Sair deste aparelho').click(); pg.wait_for_selector('#gate', timeout=8000)
    confere('editor: sair volta ao login', pg.locator('#gate').count() == 1)
    confere('editor: sem erros', not errs, errs); b.close()

    # 3. conta fora da equipe
    BE = Backend(membro=False); b, pg, errs = abrir(pw, BE)
    pg.goto('http://127.0.0.1:8765/index.html'); pg.wait_for_selector('#gate'); pg.fill('#g-email', 'x@y.com'); pg.fill('#g-senha', 'abcdefgh'); pg.click('#gate button[type=submit]'); pg.wait_for_timeout(3000)
    confere('fora da equipe: mostra acesso não liberado', 'Acesso não liberado' in pg.inner_text('#gate'))
    confere('fora da equipe: não lê nenhum dado', not [l for l in BE.log if l[1] == '/rest/v1/docs']); b.close()

    # 4. somente leitura
    BE = Backend(papel='leitura'); BE.docs[('ordens', 'o1')] = {'id': 'o1', 'titulo': 'Existente'}
    b, pg, errs = abrir(pw, BE); entrar(pg)
    confere('leitura: abre sem gravar nada', not [l for l in BE.log if l[0] in ('POST', 'DELETE') and 'docs' in l[1]]); b.close()

    # 5. dados da demonstração vão para o app real (mesmo aparelho e arquivo de backup)
    def dialogos(pg, exemplos):
        pg.on('dialog', lambda d: d.dismiss() if ('de exemplo' in d.message and not exemplos) else d.accept())
    def escritorio(pg): pg.evaluate("location.hash='escritorio'"); pg.wait_for_timeout(800)
    def sem_blob_local(docs):
        refs = [f for d in docs.values() for f in (d.get('fotos') or []) + ([d['capa']] if d.get('capa') else [])]
        return all(not ({'b', 'vb', 'd'} & set(f)) for f in refs), refs
    b = pw.chromium.launch(**({'executable_path': CHROME} if CHROME else {}), args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 400, 'height': 860}, service_workers='block', accept_downloads=True)
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)))
    pg.goto('http://127.0.0.1:8765/index.html'); pg.wait_for_timeout(3600)
    pg.get_by_text('Nova ordem').first.click(); pg.fill('#n-t', 'Visita feita na demo')
    pg.locator('form .primary, form button[type=submit]').first.click(); pg.wait_for_timeout(1500)
    pg.locator('input[type=file]').first.set_input_files(FOTO); pg.wait_for_timeout(2500)
    escritorio(pg)
    with pg.expect_download() as dl: pg.get_by_text('Salvar backup').click()
    ZIP = '/tmp/caderno-backup-teste.zip'; dl.value.save_as(ZIP)
    confere('demo: backup salvo', os.path.getsize(ZIP) > 1000)
    BE = Backend()
    pg.route('**/config.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=CFG))
    pg.route('https://fake.supabase.co/**', BE.handle)
    entrar(pg); escritorio(pg)
    confere('importar: oferece trazer os dados do aparelho', pg.get_by_text('Trazer da demonstração deste aparelho').count() == 1)
    dialogos(pg, exemplos=False)
    pg.get_by_text('Trazer da demonstração deste aparelho').click(); pg.wait_for_timeout(4000)
    ords = {k[1]: d for k, d in BE.docs.items() if k[0] == 'ordens'}
    confere('importar (aparelho): ordem da demo no servidor', [d['titulo'] for d in ords.values()] == ['Visita feita na demo'], ords)
    confere('importar (aparelho): exemplos ficaram de fora', not [k for k in BE.docs if k[1].startswith(('o-', 'p-'))])
    ok, refs = sem_blob_local(BE.docs)
    confere('importar (aparelho): foto enviada e referenciada', ok and len(refs) == 1 and refs[0].get('a') in BE.files and len(BE.files) == 1, (refs, list(BE.files)))
    confere('importar (aparelho): aviso some depois', pg.get_by_text('Trazer da demonstração deste aparelho').count() == 0)
    antes = dict(BE.docs); nfiles = len(BE.files)
    pg.locator('input[accept*=zip]').set_input_files(ZIP); pg.wait_for_timeout(2500)
    confere('importar de novo: não duplica', BE.docs == antes and len(BE.files) == nfiles)
    confere('importar: sem erros', not errs, errs); b.close()

    # 6. arquivo de backup em outro aparelho, com os exemplos
    BE = Backend(); BE.docs[('ordens', 'oexistente1')] = {'n': 3, 'titulo': 'Já existia', 'fotos': []}
    b, pg, errs = abrir(pw, BE); entrar(pg); escritorio(pg)
    confere('arquivo: sem dados da demo no aparelho, não oferece trazer', pg.get_by_text('Trazer da demonstração deste aparelho').count() == 0)
    dialogos(pg, exemplos=True)
    pg.locator('input[accept*=zip]').set_input_files(ZIP); pg.wait_for_timeout(6000)
    ords = {k[1]: d for k, d in BE.docs.items() if k[0] == 'ordens'}
    confere('arquivo: ordens e projetos de exemplo entram', len(ords) == 10 and len([k for k in BE.docs if k[0] == 'projetos']) == 4, len(BE.docs))
    confere('arquivo: datas relativas viram datas fixas', all('rel' not in d and d.get('data') for d in ords.values() if d['titulo'] != 'Já existia'))
    confere('arquivo: números não repetem os que já existiam', sorted(d['n'] for d in ords.values()) == list(range(3, 13)), sorted(d['n'] for d in ords.values()))
    ok, refs = sem_blob_local(BE.docs)
    confere('arquivo: só a foto real vai para o armazenamento', ok and len(BE.files) == 1)
    confere('arquivo: existente intacto', BE.docs[('ordens', 'oexistente1')]['titulo'] == 'Já existia')
    confere('arquivo: sem erros', not errs, errs); b.close()

    # 7. backup com vídeo (até 50 MB) e foto embutida no próprio dado
    import zipfile, json as _j
    VZ = '/tmp/caderno-backup-video.zip'
    dados = {'app': 'caderno-ana-luisa', 'versao': 1, 'criado': '2026-12-01T12:00:00Z', 'projs': {},
             'ordens': {'ovideo1': {'n': 1, 'titulo': 'Com vídeo', 'data': '2026-11-30', 'fotos': [
                 {'id': 'f1', 'v': 1, 'vm': 'video/mp4', 'vd': 3, 'vb': 'v1', 'b': 'b1', 'c': 'Vídeo da obra', 'em': '2026-11-30T10:00:00Z'},
                 {'id': 'f2', 'd': 'data:image/jpeg;base64,' + base64.b64encode(JPEG).decode(), 'c': 'Foto antiga', 'em': '2026-11-30T10:01:00Z'}],
                 'hist': [], 'checklist': []}},
             'midias': {'v1': {'arq': 'midia/v1.mp4', 'tipo': 'video/mp4'}, 'b1': {'arq': 'midia/b1.jpg', 'tipo': 'image/jpeg'}}}
    with zipfile.ZipFile(VZ, 'w', zipfile.ZIP_STORED) as z:
        z.writestr('dados.json', _j.dumps(dados)); z.writestr('midia/v1.mp4', b'\0' * 2048); z.writestr('midia/b1.jpg', JPEG)
    BE = Backend(); b, pg, errs = abrir(pw, BE); entrar(pg); escritorio(pg); dialogos(pg, exemplos=False)
    pg.locator('input[accept*=zip]').set_input_files(VZ); pg.wait_for_timeout(3000)
    o = BE.docs.get(('ordens', 'ovideo1')) or {}
    fs = o.get('fotos') or [{}, {}]
    confere('vídeo: vídeo e capa enviados', fs[0].get('va') in BE.files and fs[0].get('a') in BE.files and len(BE.files[fs[0]['va']]) >= 2048, fs)
    confere('vídeo: foto embutida enviada', fs[1].get('a') in BE.files and 'd' not in fs[1] and len(BE.files) == 3)
    confere('vídeo: legenda e dados preservados', fs[0].get('c') == 'Vídeo da obra' and fs[0].get('vd') == 3 and o.get('n') == 1 and o.get('data') == '2026-11-30')
    confere('vídeo: sem erros', not errs, errs); b.close()

    # 8. biblioteca: guardar projeto concluído e trazer de volta, sem apagar nada
    BE = Backend()
    BE.docs[('projetos', 'p1')] = {'nome': 'Casa Concluída', 'tipo': 'Casa', 'cliente': 'Cliente Teste', 'local': 'Rio', 'area': 100,
        'hon': {'m2': 100, 'meta': 100}, 'etapas': [{'n': 'Projeto', 'pct': 100, 'h': 10, 'st': 'Entregue'}], 'fotos': [], 'programa': []}
    BE.docs[('projetos', 'p2')] = {'nome': 'Obra Em Andamento', 'tipo': 'Apartamento', 'cliente': 'Outro', 'local': 'Rio', 'area': 50,
        'hon': {'m2': 100, 'meta': 100}, 'etapas': [{'n': 'Projeto', 'pct': 100, 'h': 10, 'st': 'Em andamento'}], 'fotos': [], 'programa': []}
    b, pg, errs = abrir(pw, BE); entrar(pg)
    pg.locator('#nav button').nth(2).click(); pg.wait_for_timeout(500)
    pg.get_by_text('Casa Concluída').click(); pg.wait_for_timeout(500)
    pg.click('#guardar-projeto'); pg.click('#guardar-projeto'); pg.wait_for_timeout(1500)
    d = BE.docs.get(('projetos', 'p1')) or {}
    confere('biblioteca: projeto guardado no servidor, sem apagar', bool(d.get('arquivado')) and d.get('nome') == 'Casa Concluída' and
            not [l for l in BE.log if l[0] == 'DELETE'])
    confere('biblioteca: aparece na Biblioteca', 'Casa Concluída' in pg.inner_text('#root') and 'Biblioteca' in pg.inner_text('#root'))
    pg.reload(); pg.wait_for_timeout(5000)
    pg.goto('http://127.0.0.1:8765/index.html#projetos'); pg.wait_for_timeout(4000)
    t = pg.inner_text('#root')
    confere('biblioteca: some da tela de Projetos', 'Casa Concluída' not in t and 'Obra Em Andamento' in t and '1 projeto guardado' in t, t[:300])
    pg.locator('#nav button').nth(0).click(); pg.wait_for_timeout(500)
    confere('biblioteca: some da tela Hoje', 'Casa Concluída' not in pg.inner_text('#root'))
    pg.locator('#nav button').nth(2).click(); pg.click('#abrir-biblioteca'); pg.wait_for_timeout(500)
    pg.get_by_text('Casa Concluída').click(); pg.wait_for_timeout(500)
    confere('biblioteca: projeto guardado continua consultável', pg.locator('#aviso-biblioteca').count() == 1 and 'Etapas' in pg.inner_text('#root'))
    pg.screenshot(path='/tmp/bib-projeto.png', full_page=False)
    pg.click('#restaurar-projeto'); pg.wait_for_timeout(1500)
    confere('biblioteca: trazer de volta', 'arquivado' not in (BE.docs.get(('projetos', 'p1')) or {'arquivado': 1}))
    pg.goto('http://127.0.0.1:8765/index.html#projetos'); pg.wait_for_timeout(1500)
    confere('biblioteca: volta para a tela de Projetos', 'Casa Concluída' in pg.inner_text('#root'))
    confere('biblioteca: sem erros', not errs, errs); b.close()

print('\nTudo certo.' if not falhas else '\nFalhas: %s' % falhas)
sys.exit(1 if falhas else 0)
