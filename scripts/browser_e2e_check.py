# -*- coding: utf-8 -*-
"""真实 Edge 浏览器 E2E：签署库/外部验证页点击链路。"""
import argparse, json, os, sys, time
from pathlib import Path

# ★ Windows 控制台默认 GBK：最终 JSON print 含非 ASCII（≈/中文）会抛 UnicodeEncodeError，
#   与本轮 fidelity_gate 同类问题。统一按 UTF-8 输出。
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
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
    ap.add_argument('--headless', action='store_true', help='兼容参数：始终无头运行')
    ap.add_argument('--visible', action='store_true', help='兼容旧参数：忽略，始终无头')
    ap.add_argument('--pause', type=float, default=1.2, help='可见模式下每步停留秒数')
    ap.add_argument('--hold', type=float, default=5.0, help='结束前保留浏览器窗口秒数')
    args, _ = ap.parse_known_args()
    port = PORT
    token = TOKEN
    base_url = f'https://127.0.0.1:{port}'
    edge = EDGE
    # 用户要求：所有命令无头，不再提供可见浏览器模式。
    headless = True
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
        d.get(base_url + sep + 't=' + token + '&e2e=1')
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
        WebDriverWait(d, 15).until(lambda x: any(ch.isdigit() for ch in x.find_element(By.ID, 'signoff-tab-signed').text))
        tab_text = d.find_element(By.ID, 'signoff-tab-signed').text
        step('signoff_page', '已签署库' in tab_text, tab_text)

        d.find_element(By.ID, 'signoff-tab-signed').click()
        WebDriverWait(d, 10).until(lambda x: 'run_' in x.find_element(By.ID, 'signoff-body').text)
        signed_text = d.find_element(By.ID, 'signoff-body').text
        step('signed_list', 'partial' in signed_text or 'unsolved' in signed_text or 'solved' in signed_text,
             signed_text[:300])
        # 选择带完整产物追溯的固定签署记录；外部基准签署记录可能没有 artifact_trace。
        _signed = d.find_elements(By.CSS_SELECTOR, '[data-sig-action="signed"]')
        btn = next((b for b in _signed if '20261106_182411' in (b.text or '')), _signed[0] if _signed else None)
        if not btn:
            raise RuntimeError('signed row missing')
        d.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
        time.sleep(0.3)
        d.execute_script("arguments[0].click();", btn)
        WebDriverWait(d, 15).until(lambda x: x.find_element(By.ID, 'detail').is_displayed())
        detail_title = d.find_element(By.ID, 'detail-title').text
        detail_body = d.find_element(By.ID, 'detail-body').text
        step('signed_detail', '已签署' in detail_title and '产物追溯' in detail_body
             and '综合评语' in detail_body, detail_title + ' | ' + detail_body[:300])
        d.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
        time.sleep(0.5)

        # SA 人工反馈：SA 面板独立库 + 分类 + 选择 + 独立填写页 + 提交。
        d.execute_script("closeSheet(); openSheet('view-agent');")
        WebDriverWait(d, 10).until(EC.visibility_of_element_located((By.ID, 'view-agent')))
        tab10 = d.find_element(By.CSS_SELECTOR, '[data-agent-tab="10"]')
        d.execute_script("arguments[0].click();", tab10)
        WebDriverWait(d, 30).until(
            lambda x: len(x.find_elements(By.CSS_SELECTOR, '[data-safb-select]')) > 0)
        step('sa_feedback_list', True,
             d.find_element(By.ID, 'agent-safb-list').text[:200])
        sel = d.find_elements(By.CSS_SELECTOR, '[data-safb-select]')
        if not sel:
            raise RuntimeError('SA feedback select button missing')
        d.execute_script("arguments[0].click();", sel[0])
        WebDriverWait(d, 15).until(EC.presence_of_element_located((By.ID, 'agent-safb-note')))
        step('sa_feedback_form', '评级' in d.find_element(By.ID, 'agent-safb-form').text,
             d.find_element(By.ID, 'agent-safb-form').text[:200])
        cat = d.find_elements(By.CSS_SELECTOR, '[data-safb-cat="quality"]')
        if cat:
            d.execute_script("arguments[0].click();", cat[0])
        note = d.find_element(By.ID, 'agent-safb-note')
        note.clear()
        note.send_keys('browser e2e SA feedback')
        d.find_element(By.CSS_SELECTOR, '[data-safb-submit]').click()
        WebDriverWait(d, 30).until(
            lambda x: EC.visibility_of_element_located((By.ID, 'agent-safb-list'))(x)
            or '失败' in x.find_element(By.ID, 'view-agent').text)
        time.sleep(0.8)
        step('sa_feedback_submit',
             '失败' not in d.find_element(By.ID, 'view-agent').text,
             d.find_element(By.ID, 'view-agent').text[:200])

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
