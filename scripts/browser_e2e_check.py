# -*- coding: utf-8 -*-
"""真实 Edge 浏览器 E2E：签署库/外部验证页点击链路。"""
import argparse, json, os, sys, time
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

ROOT = Path('.').resolve()
PORT = int(os.environ.get('DGTF_APP_PORT') or 8765)
TOKEN = (ROOT / 'dgtf_memory' / '.access_token').read_text(encoding='utf-8').strip()
EDGE = os.environ.get('DGTF_EDGE') or r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--headless', action='store_true', help='无头运行（CI 用；默认打开可见浏览器）')
    ap.add_argument('--visible', action='store_true', help='兼容旧参数：显示浏览器（默认已显示）')
    ap.add_argument('--pause', type=float, default=1.2, help='可见模式下每步停留秒数')
    ap.add_argument('--hold', type=float, default=5.0, help='结束前保留浏览器窗口秒数')
    ap.add_argument('--url', default='', help='App 基础 URL；远程/局域网时填，如 https://host:8765')
    ap.add_argument('--token', default='', help='访问口令；远程时可直接传，避免依赖本地 token 文件')
    ap.add_argument('--edge', default='', help='Edge/Chromium 可执行文件路径；省略时用环境默认')
    args, _ = ap.parse_known_args()
    port = int(os.environ.get('DGTF_APP_PORT') or 8765)
    token = str(args.token or '').strip()
    if not token:
        token = (ROOT / 'dgtf_memory' / '.access_token').read_text(encoding='utf-8').strip()
    base_url = str(args.url or '').strip() or f'https://127.0.0.1:{port}'
    edge = str(args.edge or os.environ.get('DGTF_EDGE') or r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')
    headless = bool(args.headless) or str(os.environ.get('DGTF_E2E_HEADLESS') or '0') == '1'
    if args.visible:
        headless = False
    opts = Options()
    if edge and Path(edge).is_file():
        opts.binary_location = edge
    flags = ['--ignore-certificate-errors', '--disable-gpu', '--start-maximized', '--no-sandbox']
    if headless:
        flags.insert(0, '--headless=new')
    for a in flags:
        opts.add_argument(a)
    opts.accept_insecure_certs = True
    d = webdriver.Edge(options=opts)
    out = {'schema': 'dgtf.browser_e2e.v1', 'ok': False, 'steps': []}
    try:
        def step(name, ok, detail=''):
            out['steps'].append({'step': name, 'ok': bool(ok), 'detail': str(detail)[:500]})
            if not ok:
                raise AssertionError(name + ': ' + str(detail))
            if not headless:
                time.sleep(max(0.0, args.pause))

        sep = '&' if '?' in base_url else '?'
        d.get(base_url + sep + 't=' + token)
        WebDriverWait(d, 20).until(EC.presence_of_element_located((By.ID, 'drawer-btn')))
        step('load_app', True, d.title)

        d.execute_script("document.querySelector('#drawer-btn').click()")
        time.sleep(1.0)
        drawer_open = d.execute_script("return document.querySelector('#drawer').classList.contains('open')")
        step('drawer_open', drawer_open, 'drawer.open=' + str(drawer_open))
        d.execute_script("openSheet('view-signoff')")
        time.sleep(0.8)
        d.execute_script("document.querySelector('#view-signoff').scrollIntoView()")
        WebDriverWait(d, 10).until(EC.visibility_of_element_located((By.ID, 'view-signoff')))
        WebDriverWait(d, 15).until(lambda x: '3' in x.find_element(By.ID, 'signoff-tab-signed').text)
        tab_text = d.find_element(By.ID, 'signoff-tab-signed').text
        step('signoff_page', '已签署库' in tab_text, tab_text)

        d.find_element(By.ID, 'signoff-tab-signed').click()
        WebDriverWait(d, 10).until(lambda x: 'run_' in x.find_element(By.ID, 'signoff-body').text)
        signed_text = d.find_element(By.ID, 'signoff-body').text
        step('signed_list', 'partial' in signed_text or 'unsolved' in signed_text or 'solved' in signed_text,
             signed_text[:300])
        btn = d.find_element(By.CSS_SELECTOR, '[data-sig-action="signed"]')
        btn.click()
        WebDriverWait(d, 10).until(EC.visibility_of_element_located((By.ID, 'detail')))
        detail_title = d.find_element(By.ID, 'detail-title').text
        detail_body = d.find_element(By.ID, 'detail-body').text
        step('signed_detail', '已签署' in detail_title and '产物追溯' in detail_body
             and '综合评语' in detail_body, detail_title + ' | ' + detail_body[:300])
        d.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
        time.sleep(0.5)

        d.execute_script("closeSheet(); openSheet('view-external');")
        WebDriverWait(d, 10).until(EC.visibility_of_element_located((By.ID, 'view-external')))
        WebDriverWait(d, 15).until(lambda x: '规则验证' in x.find_element(By.ID, 'external-body').text)
        d.find_element(By.ID, 'ext-tab-ai').click()
        WebDriverWait(d, 10).until(lambda x: 'AI 双评' in x.find_element(By.ID, 'external-body').text)
        d.find_element(By.CSS_SELECTOR, '[data-ext-action="detail"]').click()
        WebDriverWait(d, 10).until(EC.visibility_of_element_located((By.ID, 'detail')))
        ext_title = d.find_element(By.ID, 'detail-title').text
        ext_body = d.find_element(By.ID, 'detail-body').text
        step('external_detail', '外部验证' in ext_title and '综合评语' in ext_body,
             ext_title + ' | ' + ext_body[:300])

        btn_new = d.find_element(By.ID, 'btn-new-version')
        step('version_button_hidden', not btn_new.is_displayed(), 'displayed=' + str(btn_new.is_displayed()))
        out['ok'] = all(x['ok'] for x in out['steps'])
        if not headless and args.hold > 0:
            time.sleep(max(0.0, args.hold))
    except Exception as e:
        out['error'] = f'{type(e).__name__}: {e}'
    finally:
        try:
            d.save_screenshot(str(ROOT / 'docs' / 'browser_e2e_latest.png'))
        except Exception:
            pass
        try:
            d.quit()
        except Exception:
            pass
    (ROOT / 'docs' / 'browser_e2e_latest.json').write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'ok': out['ok'], 'steps': out['steps'], 'error': out.get('error', '')}, ensure_ascii=False))
    return 0 if out['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
