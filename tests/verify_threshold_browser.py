"""Shipped production card: gauge pointer/keyboard gestures, draft races and the 0.7.0 gauge geometry contract.

The 0.4.0 approved-A slider fixture (fixtures/approved-threshold-a.html) records the superseded
slider design and stays frozen as history; the gauge design approved 2026-12-24 is verified here
through production-internal geometry contracts plus the frozen provenance fixture
approved-threshold-gauge-v1.html (hash-locked, recorded by the release gate).
"""
from pathlib import Path
import hashlib
import json
import os
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1]
GAUGE_FIXTURE = ROOT / 'tests/fixtures/approved-threshold-gauge-v1.html'
GAUGE_FIXTURE_SHA256 = '94c4679e0a1c50b924298e9579961f189876dcf1b06ad5359f1f05384a29d733'
assert hashlib.sha256(GAUGE_FIXTURE.read_bytes()).hexdigest() == GAUGE_FIXTURE_SHA256, 'approved gauge fixture provenance changed'
OUT = ROOT / 'tests/evidence'
OUT.mkdir(exist_ok=True)
with sync_playwright() as p:
    edge = Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
    browser = p.chromium.launch(executable_path=os.environ.get('HERMES_TEST_BROWSER') or (str(edge) if edge.exists() else None), headless=True)
    page = browser.new_page(viewport={'width':1530, 'height':1200})
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_content('<!doctype html><body style="margin:0"></body>')
    page.add_script_tag(path=str(ROOT/'www/uninus-greenhouse-fan-card.js'))
    page.evaluate('''()=>{
      window.calls=[];
      window.snap={entry_id:'demo-group',revision:1,policy_revision:0,control_mode:'auto',policy:{temperature_on:29,temperature_off:25,humidity_on:93.4,humidity_off:81,duration_seconds:120},devices:[{device_id:'a',name:'A1 排熱風扇',fan_entity:'switch.demo_a'},{device_id:'b',name:'A2 排熱風扇',fan_entity:'switch.demo_b'}],bindings:{'switch.demo_a':{temperature_entity:'sensor.temp_a',humidity_entity:'sensor.hum_a'},'switch.demo_b':{temperature_entity:'sensor.temp_b',humidity_entity:'sensor.hum_b'}},runtime:{'switch.demo_a':{mode:'auto'},'switch.demo_b':{mode:'auto'}}};
      window.fakeHass={user:{is_admin:true},states:{'switch.demo_a':{state:'on',attributes:{}},'switch.demo_b':{state:'off',attributes:{}},'sensor.temp_a':{state:'30.2',attributes:{device_class:'temperature',unit_of_measurement:'°C'}},'sensor.hum_a':{state:'88',attributes:{device_class:'humidity',unit_of_measurement:'%'}},'sensor.temp_b':{state:'26.8',attributes:{device_class:'temperature',unit_of_measurement:'°C'}},'sensor.hum_b':{state:'76',attributes:{device_class:'humidity',unit_of_measurement:'%'}}},callWS:async msg=>{calls.push(msg);if(msg.type.endsWith('/groups'))return[{entry_id:'demo-group',name:'Demo',loaded:true}];if(msg.type.endsWith('/save_thresholds'))return new Promise((resolve,reject)=>{window.finishSave=()=>{Object.assign(snap.policy,msg.thresholds);snap.policy_revision++;resolve(structuredClone(snap))};window.failSave=code=>reject({code,message:code})});return structuredClone(snap)}};
      window.card=document.createElement('uninus-greenhouse-fan-card');card.style.width='720px';document.body.append(card);card.setConfig({entry_id:'demo-group',name:'Greenhouse fans',subtitle_text:'前台門檻調整 · 設計審核 Demo',items:snap.devices,layout:'2',theme:'light'});card.hass=fakeHass;
    }''')
    page.wait_for_function('card.snapshot && !card.loading')
    host = page.locator('uninus-greenhouse-fan-card')
    host.locator('.global summary').click()
    page.wait_for_function('card.expanded')
    # Gauge structure replaces the four legacy range inputs; nothing regresses to sliders.
    assert host.locator('.threshold-group').count() == 2
    assert host.locator('.global-body .grip[role=slider]').count() == 4
    assert host.locator('.global-body input[type=range]').count() == 0
    assert host.locator('input[type=range]').count() == 0
    assert host.locator('.fans .grip, .fans [role=slider]').count() == 0
    assert host.locator('.global-body .gchip').count() == 4
    assert host.locator('.global-body .gauge').count() == 2
    assert host.locator('.global-body .g-edge').count() == 4
    assert host.locator('.zone-legend').count() == 1
    grip_on = host.get_by_role('slider', name='溫度啟動上限')
    grip_off = host.get_by_role('slider', name='溫度停止下限')
    # Chips show the saved policy exactly; untouched legacy fractions keep their precision.
    assert host.locator('[data-chip="temperature:on"]').inner_text() == '29 啟動'
    assert host.locator('[data-chip="temperature:off"]').inner_text() == '25 停止'
    assert host.locator('[data-chip="humidity:on"]').inner_text() == '93.4 啟動'
    assert host.locator('[data-chip="humidity:off"]').inner_text() == '81 停止'
    assert page.evaluate('()=>card.thresholdDraft') is None
    # Drag stacking contract: while the pointer holds a grip, that grip's capsule
    # paints above the other grip's capsule, so close values stay readable.
    box_off = grip_off.bounding_box()
    page.mouse.move(box_off['x']+box_off['width']/2, box_off['y']+box_off['height']/2)
    page.mouse.down()
    stacking = page.evaluate('''()=>{const s=card.shadowRoot,off=s.querySelector('[data-chip="temperature:off"]'),on=s.querySelector('[data-chip="temperature:on"]');return {live:off.classList.contains('live'),zOff:Number(getComputedStyle(off).zIndex),zOn:Number(getComputedStyle(on).zIndex)}}''')
    assert stacking['live'] and stacking['zOff'] > stacking['zOn'], stacking
    page.mouse.up()
    assert page.evaluate('''()=>!card.shadowRoot.querySelector('[data-chip="temperature:off"]').classList.contains('live')''')
    assert page.evaluate('()=>card.thresholdDraft') is None
    page.evaluate('()=>window.originalGrip=card.shadowRoot.querySelector("#temperature_on")')
    # Pointer remains on the same connected node across live hass and snapshot refresh.
    band = page.evaluate('''()=>{const b=card.shadowRoot.querySelector('[data-band="temperature"]').getBoundingClientRect();return {x:b.x,y:b.y,w:b.width,h:b.height}}''')
    box = grip_on.bounding_box()
    page.mouse.move(box['x']+box['width']/2, box['y']+box['height']/2)
    page.mouse.down()
    page.mouse.move(band['x']+band['w']*0.58, band['y']+band['h']/2, steps=8)
    page.evaluate('async()=>{card.hass={...fakeHass};await card.load()}')
    assert page.evaluate('()=>originalGrip===card.shadowRoot.querySelector("#temperature_on") && originalGrip.isConnected')
    page.mouse.move(band['x']+band['w']*0.75, band['y']+band['h']/2, steps=8)
    page.mouse.up()
    value = page.evaluate('()=>card.thresholdDraft.values.temperature_on')
    assert type(value) is int and value > 30, value
    assert host.locator('[data-chip="temperature:on"]').inner_text() == f'{value} 啟動'
    # Dragging alone never writes: saved policy, summary and device capsules keep the old thresholds.
    assert page.evaluate('()=>card.snapshot.policy.temperature_on') == 29
    assert host.locator('.limit-pair').first.inner_text().endswith('29 / 25 °C')
    assert host.locator('.fan-item').first.locator('.threshold-high').count() == 1
    assert page.evaluate('()=>calls.filter(x=>x.type.endsWith("/save_thresholds")).length') == 0
    # The per-group dirty pill marks the edited metric only.
    assert host.locator('[data-dirty="temperature"]').is_visible()
    assert not host.locator('[data-dirty="humidity"]').is_visible()
    # Keyboard: arrows nudge by one, focus survives a live refresh, cancel reloads saved.
    grip_on.focus()
    page.keyboard.press('ArrowRight')
    assert page.evaluate('()=>card.thresholdDraft.values.temperature_on') == value+1
    page.evaluate('async()=>{card.hass={...fakeHass};await card.load()}')
    assert page.evaluate('()=>card.shadowRoot.activeElement===originalGrip')
    host.get_by_role('button', name='取消修改').click()
    page.wait_for_function('!card.loading')
    assert page.evaluate('()=>card.thresholdDraft') is None
    assert grip_on.get_attribute('aria-valuenow') == '29'
    assert page.evaluate('()=>calls.filter(x=>x.type.endsWith("/save_thresholds")).length') == 0
    # Structural stop<=start: Home on the start grip clamps to the stop value instead of crossing;
    # thresholdValidation stays as the save-time backstop for programmatic or legacy states.
    grip_on.focus(); page.keyboard.press('Home')
    assert page.evaluate('()=>card.thresholdDraft.values.temperature_on') == 25
    assert host.locator('.validation').is_hidden()
    assert host.get_by_role('button', name='儲存門檻').is_enabled()
    page.evaluate('()=>card.editThreshold("temperature_on",10)')
    assert host.get_by_role('button', name='儲存門檻').is_disabled()
    assert '停止下限不可高於' in host.locator('.validation').inner_text()
    host.get_by_role('button', name='取消修改').click(); page.wait_for_function('!card.loading')
    # Explicit save: pending serialization, exactly one write, revision-checked completion.
    grip_on.focus(); page.keyboard.press('ArrowRight')
    host.get_by_role('button', name='儲存門檻').click()
    assert host.get_by_role('button', name='儲存門檻').is_disabled()
    assert host.get_by_role('button', name='取消修改').is_disabled()
    assert host.get_by_role('switch').is_disabled()
    assert host.locator('[data-mode=on]').first.is_disabled()
    page.evaluate('()=>card.saveThresholds()')
    assert page.evaluate('()=>calls.filter(x=>x.type.endsWith("/save_thresholds")).length') == 1
    assert page.evaluate('()=>card.snapshot.policy.temperature_on') == 29
    page.evaluate('()=>finishSave()'); page.wait_for_function('!card.operation')
    assert page.evaluate('()=>card.thresholdDraft') is None
    assert page.evaluate('()=>card.snapshot.policy.temperature_on') == 30
    assert page.evaluate('()=>card.snapshot.policy.duration_seconds') == 120
    # Failed persistence keeps draft and effective policy; an external change goes stale explicitly.
    grip_on.focus(); page.keyboard.press('ArrowRight'); host.get_by_role('button', name='儲存門檻').click()
    page.evaluate("()=>failSave('save_failed')"); page.wait_for_function('!card.operation')
    assert page.evaluate('()=>card.thresholdDraft.values.temperature_on') == 31
    assert page.evaluate('()=>card.snapshot.policy.temperature_on') == 30
    assert '草稿保留' in host.locator('.validation').inner_text(), host.locator('.validation').inner_text()
    page.evaluate('async()=>{snap.policy.temperature_on=33;snap.policy_revision++;await card.load()}')
    assert page.evaluate('()=>card.thresholdDraft.values.temperature_on') == 31
    assert host.get_by_role('button', name='儲存門檻').is_disabled()
    assert '其他介面修改' in host.locator('.validation').inner_text()
    assert page.evaluate('()=>card.thresholdDraft.revision') == 1
    host.get_by_role('button', name='取消修改').click(); page.wait_for_function('!card.loading')
    assert grip_on.get_attribute('aria-valuenow') == '33'
    grip_on.focus(); page.keyboard.press('ArrowRight'); host.get_by_role('button', name='儲存門檻').click()
    page.evaluate("()=>failSave('conflict')"); page.wait_for_function('!card.operation')
    assert '其他介面修改' in host.locator('.validation').inner_text()
    host.get_by_role('button', name='取消修改').click(); page.wait_for_function('!card.loading')
    # Valid legacy native endpoints expand the gauge scale rather than clipping.
    page.evaluate('async()=>{snap.policy.temperature_on=70;snap.policy.temperature_off=-10;snap.policy_revision++;await card.load()}')
    assert grip_on.get_attribute('aria-valuemax') == '70'
    assert grip_on.get_attribute('aria-valuenow') == '70'
    assert grip_off.get_attribute('aria-valuemin') == '-10'
    assert grip_off.get_attribute('aria-valuenow') == '-10'
    assert host.locator('[data-group="temperature"] .g-edge').first.inner_text() == '-10'
    assert host.locator('[data-group="temperature"] .g-edge.max').inner_text() == '70'
    assert '−10～70' in host.locator('.threshold-group').first.inner_text()
    # Dirty scope is invalidated; detached completion cannot touch new UI.
    grip_on.focus(); page.keyboard.press('ArrowLeft'); host.get_by_role('button', name='儲存門檻').click()
    page.evaluate('()=>{card.remove();finishSave()}')
    page.wait_for_timeout(20)
    assert page.evaluate('()=>card.snapshot') is None
    assert page.evaluate('()=>card.thresholdDraft') is None
    page.evaluate('()=>{document.body.append(card);card.hass=fakeHass}')
    page.wait_for_function('card.snapshot && !card.loading')
    page.evaluate('async()=>{snap.policy={temperature_on:29,temperature_off:25,humidity_on:93.4,humidity_off:81,duration_seconds:120};snap.policy_revision++;await card.load()}')
    # Admin and loaded-scope protections: no writes from read-only cards.
    page.evaluate('()=>{fakeHass.user.is_admin=false;card.hass={...fakeHass}}')
    assert grip_on.get_attribute('aria-disabled') == 'true'
    assert grip_on.get_attribute('tabindex') == '-1'
    before = page.evaluate('()=>calls.length')
    page.evaluate('async()=>{card.editThreshold("temperature_on",34);await card.saveThresholds()}')
    assert page.evaluate('()=>calls.length') == before
    assert page.evaluate('()=>card.thresholdDraft') is None
    page.evaluate('()=>{fakeHass.user.is_admin=true;card.hass={...fakeHass}}')
    assert grip_on.get_attribute('aria-disabled') == 'false'
    # Invalid legacy policy is visibly rejected; effective values are not replaced.
    page.evaluate('async()=>{snap.policy.temperature_on=100;snap.policy_revision++;await card.load()}')
    assert grip_on.get_attribute('aria-disabled') == 'true'
    assert '超出有效範圍' in host.locator('.validation').inner_text()
    assert page.evaluate('()=>card.snapshot.policy.temperature_on') == 100
    page.evaluate('async()=>{snap.policy.temperature_on=29;snap.policy_revision++;await card.load()}')
    # Scope replacement during a dispatched Save must ignore its old completion.
    grip_on.focus(); page.keyboard.press('ArrowRight'); host.get_by_role('button', name='儲存門檻').click()
    page.evaluate('()=>{card.setConfig({...card.config,entry_id:"missing"});finishSave()}')
    page.wait_for_function('!card.loading')
    assert page.evaluate('()=>card.snapshot') is None
    assert page.evaluate('()=>card.thresholdDraft') is None
    assert host.locator('[data-save]').is_disabled()
    page.evaluate('()=>{card.setConfig({...card.config,entry_id:"demo-group"});card.hass=fakeHass}')
    page.wait_for_function('card.snapshot && !card.loading')
    # ---- 0.7.0 gauge geometry contract: structure, overflow, stacking, touch targets,
    # ---- grip position <-> value consistency and chip text across theme x layout x width.
    page.evaluate('async()=>{snap.policy={temperature_on:29,temperature_off:25,humidity_on:93.4,humidity_off:81,duration_seconds:120};snap.policy_revision++;for(const r of Object.values(snap.runtime))r.reason="threshold_not_met";await card.load()}')
    geometry = []
    measure = '''()=>{const s=card.shadowRoot,r=s.querySelector('.threshold-grid').getBoundingClientRect();return [...s.querySelectorAll('.threshold-group,.gauge-wrap,.grip,.gchip,.g-edge,.zone-legend')].map(e=>{const b=e.getBoundingClientRect();return {class:e.className,x:b.x-r.x,y:b.y-r.y,w:b.width,h:b.height}})}'''
    positions = '''()=>{const s=card.shadowRoot,out=[];for(const g of s.querySelectorAll('.grip')){const mk=g.dataset.grip.split(':')[0];const band=s.querySelector(`[data-band="${mk}"]`).getBoundingClientRect();const vmin=Number(g.getAttribute('aria-valuemin')),vmax=Number(g.getAttribute('aria-valuemax'));const v=Number(g.getAttribute('aria-valuenow'));if(!Number.isFinite(v))continue;const expected=band.x+((v-vmin)/(vmax-vmin))*band.width;const gr=g.getBoundingClientRect();out.push({key:g.dataset.threshold,delta:Math.abs((gr.x+gr.width/2)-expected)})}return out}'''
    containment = '''()=>{const s=card.shadowRoot,c=s.querySelector('.card').getBoundingClientRect();let worst=0;for(const e of s.querySelectorAll('.grip,.gchip')){const b=e.getBoundingClientRect();worst=Math.max(worst,c.left-b.left,b.right-c.right)}return worst}'''
    chips = '''()=>Object.fromEntries([...card.shadowRoot.querySelectorAll('.gchip')].map(e=>[e.dataset.chip,e.textContent]))'''
    expected_chips = {'temperature:off':'25 停止','temperature:on':'29 啟動','humidity:off':'81 停止','humidity:on':'93.4 啟動'}
    for theme in ('light','dark'):
        for layout in ('auto','2'):
            for width in (390,500,720,1080):
                page.evaluate('args=>{const [width,theme,layout]=args;card.style.width=width+"px";card.setConfig({...card.config,theme,layout});card.hass=fakeHass}', [width,theme,layout])
                page.wait_for_function('card.snapshot && !card.loading')
                page.evaluate('()=>{card.expanded=true;card.render()}')
                actual = page.evaluate(measure)
                assert len(actual) == 17, (theme,layout,width,len(actual))
                pos = page.evaluate(positions)
                assert pos and max(d['delta'] for d in pos) <= 1.5, (theme,layout,width,pos)
                assert page.evaluate(chips) == expected_chips, (theme,layout,width,page.evaluate(chips))
                overflow = page.evaluate('()=>[...card.shadowRoot.querySelectorAll(".card,.global,.global-body,.threshold-grid,.fans")].map(e=>e.scrollWidth-e.clientWidth)')
                assert max(overflow) <= 1, (width, overflow)
                assert page.evaluate(containment) <= 1, (width, 'grip/chip escaped the card')
                assert host.locator('[data-save]').bounding_box()['height'] >= 44
                assert host.locator('.grip').first.bounding_box()['height'] >= 44
                groups = [x for x in actual if x['class']=='threshold-group']
                assert (groups[0]['y']==groups[1]['y']) == (width-34 > 520), (theme,layout,width,groups)
                geometry.append({'theme':theme,'layout':layout,'width':width,'max_position_delta':max(d['delta'] for d in pos),'overflow':overflow})
                if layout=='2' and width in (390,720):
                    host.screenshot(path=str(OUT/f'threshold-production-{theme}-{width}.png'))
    assert not errors, errors
    result={'geometry':geometry,'interaction':'gauge pointer drag, keyboard, structural clamp, Save/Cancel, validation, permissions, conflicts, failures, detach passed','errors':errors,'gauge_fixture_sha256':hashlib.sha256(GAUGE_FIXTURE.read_bytes()).hexdigest()}
    (OUT/'threshold-layout.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    browser.close()
print(json.dumps(result,ensure_ascii=False))