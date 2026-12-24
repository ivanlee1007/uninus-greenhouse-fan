"""Global card gauge ranges: real integer gestures, untouched legacy precision and CAS.

0.7.0: the four range inputs became threshold gauges (div role=slider grips with value chips).
The integer contract is unchanged - gestures produce whole 1 step values, untouched legacy
fractions keep their exact precision in chips/draft/payload until that control is edited -
and gauge gestures additionally clamp Stop<=Start structurally. Filename kept for CI,
release-gate and historical red-baseline references.
"""
from pathlib import Path
import hashlib
import json
import os
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get('CARD_TEST_SOURCE', ROOT/'www/uninus-greenhouse-fan-card.js'))
OUT = ROOT/'tests/evidence'
KEYS = ['temperature_on', 'temperature_off', 'humidity_on', 'humidity_off']
HOME_EXPECTED = {'temperature_on':21, 'temperature_off':0, 'humidity_on':61, 'humidity_off':0}
END_EXPECTED = {'temperature_on':50, 'temperature_off':37, 'humidity_on':100, 'humidity_off':90}
with sync_playwright() as p:
    edge = Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
    browser = p.chromium.launch(executable_path=os.environ.get('HERMES_TEST_BROWSER') or (str(edge) if edge.exists() else None), headless=True)
    page = browser.new_page(viewport={'width':1000, 'height':1200})
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_content('<!doctype html><body style="margin:0"></body>')
    page.add_script_tag(path=str(SOURCE))
    page.evaluate('''()=>{
      window.calls=[];
      window.snap={entry_id:'demo',revision:7,policy_revision:3,control_mode:'auto',policy:{temperature_on:37.7,temperature_off:20.3,humidity_on:90.4,humidity_off:60.2,duration_seconds:123},devices:[{device_id:'a',name:'A',fan_entity:'switch.a'}],bindings:{},runtime:{'switch.a':{mode:'auto'}}};
      window.fakeHass={user:{is_admin:true},states:{'switch.a':{state:'off',attributes:{}}},callWS:async msg=>{calls.push(msg);if(msg.type.endsWith('/groups'))return[{entry_id:'demo',name:'Demo',loaded:true}];if(msg.type.endsWith('/save_thresholds'))return new Promise((resolve,reject)=>{window.finishSave=()=>{Object.assign(snap.policy,msg.thresholds);snap.policy_revision++;resolve(structuredClone(snap))};window.failSave=code=>reject({code,message:code});window.badSave=()=>resolve({...structuredClone(snap),policy_revision:msg.expected_policy_revision+1})});return structuredClone(snap)}};
      window.card=document.createElement('uninus-greenhouse-fan-card');card.style.width='720px';card.setConfig({entry_id:'demo',items:snap.devices,layout:'2',theme:'light'});document.body.append(card);card.hass=fakeHass;
    }''')
    page.wait_for_function('card.snapshot && !card.loading')
    host = page.locator('uninus-greenhouse-fan-card')
    host.locator('.global summary').click()
    page.wait_for_function('card.expanded')

    def grip(key):
        return host.locator('#'+key)

    def suffix(key):
        return '啟動' if key.endswith('_on') else '停止'

    def chips():
        return page.evaluate('()=>Object.fromEntries([...card.shadowRoot.querySelectorAll("[data-chip]")].map(e=>[e.dataset.chip,e.textContent]))')

    def chip(key):
        kind, side = key.rsplit('_', 1)
        return chips()[f'{kind}:{side}']

    def cancel():
        host.get_by_role('button', name='取消修改').click()
        page.wait_for_function('!card.loading')

    def save_calls():
        return page.evaluate('()=>calls.filter(x=>x.type.endsWith("/save_thresholds"))')

    def assert_only_expected_writes():
        assert page.evaluate('()=>calls.every(x=>["/groups","/get","/save_thresholds"].some(s=>x.type.endsWith(s)))')

    # This must fail on the exact old bundle, before gestures or implementation.
    assert page.evaluate('()=>card.shadowRoot.querySelectorAll(".global-body input[type=range]").length') == 0
    for key in KEYS:
        control = grip(key)
        assert control.get_attribute('role') == 'slider', (key, 'gauge grips expose role=slider')
        assert control.get_attribute('aria-valuemin') == '0', key
        assert control.get_attribute('aria-valuemax') == ('50' if key.startswith('temperature') else '100'), key
    legacy = {'temperature_on':37.7, 'temperature_off':20.3, 'humidity_on':90.4, 'humidity_off':60.2}
    assert chips() == {f'{k.rsplit("_",1)[0]}:{k.rsplit("_",1)[1]}': str(v)+' '+suffix(k) for k,v in legacy.items()}
    assert page.evaluate('()=>card.thresholdDraft') is None
    initial_summary = host.locator('.limit-pair').all_text_contents()

    page.evaluate('async()=>{card.hass={...fakeHass};await card.load({background:true})}')
    assert chip('temperature_on') == '37.7 啟動'
    assert page.evaluate('()=>card.thresholdDraft') is None
    assert len(save_calls()) == 0
    gestures = []
    for key in KEYS:
        kind, side = key.rsplit('_', 1)
        control = grip(key)
        page.evaluate('key=>window.activeGrip=card.shadowRoot.getElementById(key)', key)
        band = page.evaluate(f'''()=>{{const b=card.shadowRoot.querySelector('[data-band="{kind}"]').getBoundingClientRect();return {{x:b.x,y:b.y,w:b.width}}}}''')
        box = control.bounding_box()
        # Each complete pointer gesture straddles a real background refresh.
        target = .83 if side == 'on' else .2
        page.mouse.move(box['x']+box['width']/2, box['y']+box['height']/2)
        page.mouse.down()
        page.mouse.move(band['x']+band['w']*(target-.04), box['y']+box['height']/2, steps=5)
        page.evaluate('async()=>{card.hass={...fakeHass};await card.load({background:true})}')
        assert page.evaluate('()=>activeGrip.isConnected && activeGrip===card.shadowRoot.getElementById(activeGrip.id)')
        page.mouse.move(band['x']+band['w']*target, box['y']+box['height']/2, steps=5)
        page.mouse.up()
        pointer = page.evaluate('key=>card.thresholdDraft.values[key]', key)
        assert type(pointer) is int, (key, pointer)
        assert chip(key) == str(pointer)+' '+suffix(key)
        control.focus()
        page.keyboard.press('ArrowRight')
        keyboard = page.evaluate('key=>card.thresholdDraft.values[key]', key)
        assert type(keyboard) is int and keyboard == pointer+1, (key, pointer, keyboard)
        page.evaluate('async()=>{card.hass={...fakeHass};await card.load({background:true})}')
        assert page.evaluate('()=>card.shadowRoot.activeElement===activeGrip && activeGrip.isConnected')
        assert chip(key) == str(keyboard)+' '+suffix(key)
        draft = page.evaluate('()=>card.thresholdDraft')
        assert draft['revision'] == 3
        for untouched in KEYS:
            if untouched != key:
                assert draft['values'][untouched] == legacy[untouched]
        assert host.locator('.limit-pair').all_text_contents() == initial_summary
        assert len(save_calls()) == 0
        gestures.append({'key':key, 'pointer':pointer, 'keyboard':keyboard})
        assert_only_expected_writes()
        cancel()
        assert page.evaluate('()=>card.snapshot.policy') == {**legacy, 'duration_seconds':123}
        assert chip(key) == str(legacy[key])+' '+suffix(key)
        assert len(save_calls()) == 0
        # Structural stop<=start: Home/End clamp at the opposite grip instead of crossing.
        control.focus()
        page.keyboard.press('Home')
        assert page.evaluate('key=>card.thresholdDraft.values[key]', key) == HOME_EXPECTED[key], key
        page.keyboard.press('End')
        assert page.evaluate('key=>card.thresholdDraft.values[key]', key) == END_EXPECTED[key], key
        cancel()
        assert len(save_calls()) == 0

    # Only finite numbers are rounded: invalid typed candidates remain invalid,
    # never coerced into 0/1 and never sent to the backend.
    for index in range(7):
        page.evaluate('index=>card.editThreshold("temperature_on",[true,false,NaN,Infinity,-Infinity,"38.4",null][index])', index)
        assert host.get_by_role('button', name='儲存門檻').is_disabled(), index
        page.evaluate('()=>card.saveThresholds()')
        assert len(save_calls()) == 0
        cancel()
    page.evaluate('()=>card.editThreshold("temperature_on",38.4)')
    assert page.evaluate('()=>card.thresholdDraft.values.temperature_on') == 38
    assert chip('temperature_on') == '38 啟動'
    host.get_by_role('button', name='儲存門檻').click()
    payload = save_calls()[-1]
    assert payload['expected_policy_revision'] == 3
    assert payload['thresholds'] == {**legacy, 'temperature_on':38}
    assert host.locator('.limit-pair').all_text_contents() == initial_summary
    page.evaluate('()=>badSave()')
    page.wait_for_function('!card.operation')
    assert page.evaluate('()=>card.thresholdDraft.values.temperature_on') == 38
    assert page.evaluate('()=>card.snapshot.policy.temperature_on') == 37.7
    assert host.get_by_role('button', name='儲存門檻').is_disabled()
    grip('temperature_on').focus()
    page.keyboard.press('ArrowRight')
    page.keyboard.press('ArrowLeft')
    host.get_by_role('button', name='儲存門檻').click()
    page.evaluate('()=>finishSave()')
    page.wait_for_function('!card.operation')
    assert page.evaluate('()=>card.thresholdDraft') is None
    assert page.evaluate('()=>card.snapshot.policy') == {**legacy, 'temperature_on':38, 'duration_seconds':123}
    assert chip('temperature_on') == '38 啟動'

    # Expanded bounds are whole-number tick anchors, initialized and live alike.
    page.evaluate('async()=>{snap.policy.temperature_on=70.5;snap.policy.temperature_off=-10.5;snap.policy_revision++;await card.load()}')
    assert page.evaluate('()=>card.thresholdDraft') is None
    # Parse the production markup with fixture-only numeric policy, no untrusted HTML.
    initial_attributes = page.evaluate('''()=>{const t=document.createElement("template");t.innerHTML=card.thresholdMarkup();return {grips:[...t.content.querySelectorAll("[data-grip]")].map(e=>[e.dataset.grip,e.getAttribute("aria-valuemin"),e.getAttribute("aria-valuemax")]),chips:Object.fromEntries([...t.content.querySelectorAll("[data-chip]")].map(e=>[e.dataset.chip,e.textContent]))}}''')
    assert initial_attributes['grips'][:2] == [['temperature:off','-11','71'], ['temperature:on','-11','71']], initial_attributes['grips']
    assert initial_attributes['chips']['temperature:on'] == '70.5 啟動'
    assert initial_attributes['chips']['temperature:off'] == '-10.5 停止'
    for force_render in (False, True):
        if force_render:
            page.evaluate('()=>card.render()')
        for key in KEYS[:2]:
            assert grip(key).get_attribute('aria-valuemin') == '-11', (key, force_render)
            assert grip(key).get_attribute('aria-valuemax') == '71', (key, force_render)
        assert chip('temperature_on') == '70.5 啟動'
        assert chip('temperature_off') == '-10.5 停止'
    for key, press, expected in [('temperature_on','ArrowLeft',70),('temperature_off','ArrowRight',-9)]:
        grip(key).focus()
        page.keyboard.press(press)
        assert page.evaluate('key=>card.thresholdDraft.values[key]', key) == expected, (key, expected)
        assert chip(key) == str(expected)+' '+suffix(key)
        cancel()
    assert page.evaluate('()=>card.snapshot.policy.temperature_on') == 70.5
    assert page.evaluate('()=>card.snapshot.policy.temperature_off') == -10.5
    assert len(save_calls()) == 2

    # One explicit Save of all four edited controls sends only integer fields.
    page.evaluate('async()=>{snap.policy={temperature_on:37.7,temperature_off:20.3,humidity_on:90.4,humidity_off:60.2,duration_seconds:123};snap.policy_revision++;await card.load()}')
    revision = page.evaluate('()=>card.snapshot.policy_revision')
    for key in KEYS:
        grip(key).focus()
        page.keyboard.press('ArrowRight')
    all_edited = page.evaluate('()=>card.thresholdDraft.values')
    assert all(type(v) is int for v in all_edited.values())
    host.get_by_role('button', name='儲存門檻').click()
    all_payload = save_calls()[-1]
    assert all_payload['thresholds'] == all_edited
    assert all_payload['expected_policy_revision'] == revision
    page.evaluate('()=>finishSave()')
    page.wait_for_function('!card.operation')
    assert page.evaluate('()=>card.snapshot.policy') == {**all_edited, 'duration_seconds':123}
    assert page.evaluate('()=>card.thresholdDraft') is None
    assert len(save_calls()) == 3
    assert_only_expected_writes()
    assert not errors, errors
    result = {'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(), 'gestures':gestures, 'legacy_preserved':True, 'integer_bounds':[-11,71], 'gauge_initial_attributes':initial_attributes, 'save_payload':payload, 'all_edited_payload':all_payload, 'save_calls':len(save_calls()), 'errors':errors, 'limitations':'Gauge gestures snap to whole 1 C / 1 % steps and clamp Stop<=Start structurally; chips, untouched policy and draft fields retain the exact legacy fraction until that control is edited. Rendering, polls and Cancel never round or write it.'}
    OUT.mkdir(exist_ok=True)
    (OUT/'integer-sliders-browser.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    browser.close()
print(json.dumps(result,ensure_ascii=False))