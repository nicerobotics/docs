"""Integration checks against `astro preview`; geo is mocked only in local browser cases."""
import json
import os
import re
import tempfile
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse
from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get('NICE_TEST_URL', 'http://127.0.0.1:4321').rstrip('/')
OUT = Path(os.environ.get('NICE_SCREENSHOTS', str(Path(tempfile.gettempdir()) / 'nice-i18n-screenshots')))
OUT.mkdir(parents=True, exist_ok=True)
STATUS = json.loads(Path('src/i18n/translation-status.json').read_text())
PREFIX = {'zh-CN': '', 'zh-Hant': '/zh-hant', 'en': '/en'}

class Tags(HTMLParser):
    def __init__(self, text):
        super().__init__(); self.tags = []; self.feed(text)
    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

# Audit every published language/page, not just the representative browser pages.
for page_id, status in STATUS.items():
    for lang, prefix in PREFIX.items():
        path = prefix + ('/' if page_id == 'index' else '/' + page_id + '/')
        file = Path('dist') / path.strip('/') / 'index.html'
        tags = Tags(file.read_text()).tags
        ids = {a.get('id') for _, a in tags}
        assert next(a['lang'] for t, a in tags if t == 'html') == lang, path
        assert set(status['anchors'][lang]) <= ids, (path, 'anchor map mismatch', set(status['anchors'][lang]) - ids)
        canonical = next(a['href'] for t, a in tags if t == 'link' and a.get('rel') == 'canonical')
        assert canonical == 'https://docs.nicerobotics.hk' + path, (path, canonical)
        alternatives = {a.get('hreflang'): a['href'] for t, a in tags if t == 'link' and a.get('rel') == 'alternate'}
        assert set(PREFIX) <= set(alternatives), (path, alternatives)
        for t, a in tags:
            if t not in ('a', 'img'): continue
            href = a.get('href') if t == 'a' else a.get('src')
            if not href or href.startswith(('http:', 'https:', 'mailto:', 'data:')): continue
            parsed = urlparse(href)
            target_path = parsed.path or path
            if parsed.path.startswith('/assets/') or parsed.path.startswith('/downloads/'):
                assert (Path('public') / unquote(parsed.path).lstrip('/')).is_file(), (path, href)
            elif t == 'a' and (href.startswith('/') or href.startswith('#')):
                target = Path('dist') / target_path.strip('/') / 'index.html'
                assert target.is_file(), (path, href)
                if parsed.fragment:
                    target_ids = {x.get('id') for _, x in Tags(target.read_text()).tags}
                    assert unquote(parsed.fragment) in target_ids, (path, href, 'broken section link')
print(f'Static audit: all {len(STATUS) * len(PREFIX)} pages, resources, internal links, anchors, canonical and hreflang passed.', flush=True)

def check_pending_gear_photo(page):
    panel = page.locator('variant-preview').nth(1)
    photo = panel.locator('img')
    caption = panel.locator('figcaption')
    track = panel.get_by_role('listbox')
    track.scroll_into_view_if_needed()
    expect(caption).to_have_text('NICE-02-01-003')
    expect(photo).to_have_js_property('naturalWidth', 1152)
    photo.evaluate('(image) => image.decode()')
    original = photo.element_handle()
    original_src = photo.get_attribute('src')
    delayed_path = '/assets/docs/transmission/gear/20dp-26t-aluminum-solid-web-hex.webp'
    pending = []
    page.route('**' + delayed_path, lambda route: pending.append(route))
    try:
        with page.expect_request(lambda req: req.url.endswith(delayed_path)):
            track.press('ArrowDown')
        expect(track.get_by_role('option', selected=True)).to_have_text('26T')
        expect(caption).to_have_text('NICE-02-01-003')
        assert original.evaluate('im => im.isConnected')
        expect(photo).to_have_attribute('src', original_src)
        expect(photo).to_be_visible()
        expect(photo).to_have_css('opacity', '1')

        track.press('ArrowDown')
        expect(caption).to_have_text('NICE-02-01-005')
        pending.pop().fulfill(content_type='image/webp', body=(Path('public') / delayed_path.lstrip('/')).read_bytes())
        page.wait_for_function("path => performance.getEntriesByType('resource').some(r => r.name.endsWith(path) && r.responseEnd > 0)", arg=delayed_path)
        page.evaluate('() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
        expect(caption).to_have_text('NICE-02-01-005')
        expect(photo).to_have_attribute('alt', re.compile(r'28T$'))
    finally:
        page.unroute('**' + delayed_path)
    track.press('ArrowUp')
    track.press('ArrowUp')
    expect(caption).to_have_text('NICE-02-01-003')

def gear_outline_size(picture, teeth):
    # A different camera on small gears used to make 24T -> 26T jump.
    # Check the visible outline, since the containing frame never changes.
    bounds = picture.evaluate('''im => {
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = 400;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(im, 0, 0, 400, 400);
        const rgba = ctx.getImageData(0, 0, 400, 400).data;
        let left = 400, top = 400, right = 0, bottom = 0;
        for (let i = 0; i < 400 * 400; i++) {
            if (rgba[4*i+3] < 128) continue;
            const x = i % 400, y = Math.floor(i / 400);
            left = Math.min(left, x); right = Math.max(right, x);
            top = Math.min(top, y); bottom = Math.max(bottom, y);
        }
        return [left, top, right, bottom];
    }''')
    left, top, right, bottom = bounds
    assert abs(left + right - 399) <= 2 and abs(top + bottom - 399) <= 2, (teeth, bounds)
    return right - left + 1, bottom - top + 1

def check_gear_previews(page):
    panels = page.locator('variant-preview')
    assert panels.count() == 3
    for panel, expected, initial in zip(panels.all(), [[12, 16, 18], range(20, 40, 2), range(40, 74, 2)], [16, 24, 52]):
        track = panel.get_by_role('listbox')
        options = track.get_by_role('option')
        assert options.all_text_contents() == [f'{n}T' for n in expected]
        assert track.get_by_role('option', selected=True).inner_text() == f'{initial}T'
        accessible_label = track.get_attribute('aria-label')
        assert accessible_label and accessible_label not in panel.locator('.control').inner_text()
        table = panel.locator('xpath=following::table[1]')
        headers = table.get_by_role('columnheader').all_inner_texts()
        teeth_column = next(i for i, name in enumerate(headers) if name in ('齿数', '齒數', 'Tooth count'))
        sku_column = headers.index('SKU')
        rows = table.locator('tbody tr').all()
        assert len(rows) == len(expected)
        track.press('Home')
        previous_size = None
        for i, (teeth, row) in enumerate(zip(expected, rows)):
            if i:
                track.press('ArrowDown')
            option = track.get_by_role('option', selected=True)
            assert option.inner_text() == f'{teeth}T'
            assert row.locator('td').nth(teeth_column).inner_text().lower() == f'{teeth}t'
            picture = panel.locator('img')
            expect(picture).to_have_attribute('alt', re.compile(rf' · {teeth}T$'))
            sku = row.locator('td').nth(sku_column).inner_text()
            expect(panel.locator('figcaption')).to_have_text(sku)
            if not sku:
                expect(panel.locator('figcaption')).to_be_hidden()
            assert f'/20dp-{teeth}t-' in picture.get_attribute('src')
            assert picture.get_attribute('src') == option.get_attribute('data-image')
            picture.evaluate('(im) => im.decode()')
            if teeth >= 20:
                size = gear_outline_size(picture, teeth)
                if previous_size:
                    assert max(abs(a - b) for a, b in zip(size, previous_size)) <= 8, (teeth, size, previous_size)
                previous_size = size
            else:
                model = row.locator('a[href$=".step"]')
                expect(model).to_have_attribute('href', f'/downloads/transmission/gear/{sku}.step')
        assert panel.locator('[data-step="1"]').is_disabled()
        panel.locator('[data-step="-1"]').click()
        assert track.get_by_role('option', selected=True).inner_text() == f'{expected[-2]}T'
        track.evaluate('(el) => { el.scrollTop = 0; }')
        page.wait_for_function('(el) => el.querySelector("[role=option]").getAttribute("aria-selected") === "true"', arg=track.element_handle())
        assert panel.locator('[data-step="-1"]').is_disabled()

def check_pulley_previews(page):
    panels = page.locator('variant-preview').all()
    assert len(panels) == 2
    for panel, bore, teeth in zip(panels, ('splinexs', 'hex'), [(12, 15, 18), (18, 24, 36)]):
        heading = panel.locator('xpath=preceding::h2[1]')
        assert heading.inner_text() == panel.get_attribute('data-title')
        assert (bore == 'splinexs') == ('SplineXS' in heading.inner_text())
        table = panel.locator('xpath=following::table[1]')
        assert table.locator('xpath=preceding::h2[1]').get_attribute('id') == heading.get_attribute('id')
        track = panel.get_by_role('listbox')
        labels = [f'{n}T' for n in teeth]
        assert track.get_by_role('option').all_text_contents() == labels
        assert table.locator('a[href$=".webp"]').all_inner_texts() == labels
        for i, n in enumerate(teeth):
            if i:
                track.press('ArrowDown')
            image = panel.locator('img')
            expected_src = f'/assets/docs/transmission/timing-pulley/5m-{n}t-{bore}.webp'
            expect(image).to_have_attribute('src', expected_src)
            expect(table.get_by_role('link', name=f'{n}T', exact=True)).to_have_attribute('href', expected_src)
            sku = table.locator('tbody tr').nth(i).get_by_role('cell').first.inner_text()
            assert sku == f"NICE-02-03-{i + (4 if bore == 'splinexs' else 1):03d}"
            model = table.locator('tbody tr').nth(i).locator('a[href$=".step"]')
            expect(model).to_have_attribute('href', f'/downloads/transmission/timing-pulley/{sku}.step')
            expect(panel.locator('figcaption')).to_have_text(sku)
            image.scroll_into_view_if_needed()
            page.wait_for_function('im => im.complete && im.naturalWidth > 0', arg=image.element_handle())
            image.evaluate('(im) => im.decode()')
            expect(image).to_have_css('object-fit', 'contain')
            frame = panel.locator('.frame').bounding_box()
            photo = image.bounding_box()
            # The source images have different aspect ratios. Each image box must fit its frame.
            assert all(abs(photo[key] - frame[key]) <= 1 for key in ('x', 'y', 'width', 'height')), (expected_src, photo, frame)

def check_tube_plug_previews(page):
    panel = page.locator('variant-preview')
    rows = panel.locator('xpath=following::table[1]').locator('tbody tr')
    panel.locator('.frame').scroll_into_view_if_needed()
    for index, wall in enumerate(('1.5', '2', '3')):
        if index:
            panel.locator('[data-step="1"]').click()
        image = panel.locator('img')
        expect(image).to_have_attribute('src', f'/assets/docs/hardware/tube-plugs/2550-{wall}mm.webp')
        selected = panel.get_by_role('option', selected=True)
        expect(selected).to_have_text(f'{wall} mm')
        assert selected.evaluate('''el => {
            const range = document.createRange();
            range.selectNodeContents(el);
            const text = range.getBoundingClientRect();
            const row = el.getBoundingClientRect();
            return range.getClientRects().length === 1 &&
                text.left >= row.left && text.right <= row.right &&
                text.top >= row.top && text.bottom <= row.bottom;
        }'''), wall
        cells = rows.nth(index).get_by_role('cell')
        expect(cells.nth(2)).to_have_text(f'{wall}mm')
        expect(panel.locator('figcaption')).to_have_text(cells.first.inner_text())
        page.wait_for_function('im => im.complete && im.naturalWidth === 720', arg=image.element_handle())
        image.evaluate('(im) => im.decode()')

def check_silicone_wheel_previews(page):
    panels = page.locator('variant-preview').all()
    assert len(panels) == 3
    for diameter, panel in enumerate(panels, start=2):
        track = panel.get_by_role('listbox')
        rows = panel.locator('xpath=following::table[1]').locator('tbody tr')
        assert rows.count() == 3
        for index, hardness in enumerate(('30A', '45A', '60A')):
            if index:
                track.press('ArrowDown')
            cells = rows.nth(index).get_by_role('cell')
            expect(cells.nth(2)).to_have_text(hardness)
            expect(track.get_by_role('option', selected=True)).to_have_text(hardness)
            image = panel.locator('img')
            expect(image).to_have_attribute('src', f'/assets/docs/wheels/silicone-wheel/{diameter}in-{hardness.lower()}.webp')
            expect(panel.locator('figcaption')).to_have_text(cells.first.inner_text())
            image.scroll_into_view_if_needed()
            image.evaluate('(im) => im.decode()')

def check_roller_configurator(page):
    panel = page.locator('product-configurator')
    groups = panel.get_by_role('group')
    previous_diameter = 31
    for diameter, count in [(31, 0), (46, 0), (46, 2), (31, 2), (31, 1), (46, 1), (46, 2), (46, 1)]:
        group = groups.nth(0 if diameter != previous_diameter else 1)
        value = diameter if diameter != previous_diameter else count
        group.locator(f'label:has(input[value="{value}"])').click()
        picture = panel.locator('.assembly .visible')
        assert picture.get_attribute('src').endswith(f'/assembly-{diameter}-{count}.webp')
        picture.evaluate('(image) => image.decode()')
        assert picture.evaluate('(image) => image.draggable') is False
        tube_od = 35 if diameter == 31 else 50
        fit = panel.locator('[data-fit]').inner_text()
        assert f'{tube_od} mm' in fit and '2 mm' in fit and ('壁厚' in fit or 'wall' in fit)
        plug_code = '001' if diameter == 31 else '002'
        for slot, code, qty in [('plug', plug_code, 1), ('pulley', '003', count), ('shaft', f'{count+4:03d}', 1)]:
            row = panel.locator(f'[data-slot="{slot}"]')
            assert row.locator('[data-part]').inner_text() == 'NICE-07-05-' + code
            assert row.locator('[data-qty]').inner_text() == f'×{qty}'
        if count == 0:
            tiles = panel.locator('.part-thumbnail').evaluate_all(
                """els => els.map(el => [getComputedStyle(el).backgroundColor, getComputedStyle(el).opacity,
                    getComputedStyle(el.querySelector('img')).opacity])"""
            )
            assert len(tiles) == 3 and tiles[0] == tiles[1] == tiles[2]
            assert tiles[0][0] != 'rgba(0, 0, 0, 0)' and tiles[0][1:] == ['1', '1']
        changed = {'plug'} if diameter != previous_diameter else {'pulley', 'shaft', 'shaft-screw', 'mounting-screws'}
        assert set(panel.locator('[data-changed="true"]').evaluate_all('(rows) => rows.map(r => r.dataset.slot)')) == changed
        bill = panel.locator('.bill').text_content()
        for label in ('移除', '更换', '更換', '未使用', '增加', '新增', '沿用', 'Remove', 'Replace', 'Not used', 'Add', 'Keep'):
            assert label not in bill, (diameter, count, label)
        screws = panel.locator('[data-slot="mounting-screws"]')
        assert screws.locator('[data-detail]').text_content() == ['—', 'M3*22', 'M3*35'][count]
        assert screws.locator('[data-qty]').text_content() == ('×4' if count else '×0')
        assert panel.locator('[data-slot="shaft-screw"] [data-detail]').text_content() == ['M5*45', 'M5*60', 'M5*80'][count]
        anchor = panel.locator('[data-guide]').get_attribute('href')[1:]
        panel.locator('[data-guide]').click()
        selected = page.locator('configuration-guide .choices [aria-selected="true"]')
        expect(selected).to_have_attribute('id', anchor)
        expect(page.locator('configuration-guide .route:visible')).to_have_count(1)
        previous_diameter = diameter

def check_assembly_steps(page):
    groups = page.locator('starlight-tabs').filter(has=page.locator('assembly-step-video'))
    expect(groups).to_have_count(3)
    choices = page.locator('configuration-guide .choices [role="tab"]')
    expect(choices).to_have_count(3)
    previous = None
    for index, (group, family, durations) in enumerate(zip(groups.all(), ('plug', 'single', 'double'),
                                         ([12, 10, 16], [12, 9, 10, 16], [12, 9, 10, 16]))):
        choices.nth(index).click()
        expect(group).to_be_visible()
        expect(page.locator('configuration-guide video:visible')).to_have_count(1)
        if previous is not None:
            expect(previous).to_have_js_property('paused', True)
        check_assembly_route(page, group, family, durations)
        previous = group.locator("video").first

def check_assembly_route(page, group, family, durations):
    steps = group.locator('assembly-step-video')
    expect(steps).to_have_count(len(durations))
    expect(steps.locator('details, img')).to_have_count(0)
    tabs = group.get_by_role('tab')
    for index, duration in enumerate(durations):
        tabs.nth(index).click()
        video = steps.nth(index).locator('video')
        expect(video).to_be_visible()
        replay = steps.nth(index).get_by_role('button', include_hidden=True)
        expect(video).to_have_js_property('controls', False)
        expect(video).to_have_js_property('paused', False)
        expect(replay).to_be_hidden()
        expect(video).to_have_js_property('videoWidth', 960)
        expect(video).to_have_js_property('duration', duration)
        assert video.get_attribute('poster').endswith(f'{family}-{index + 1}.webp')
        box = video.bounding_box()
        assert box['width'] <= page.viewport_size['width']
        assert abs(box['height'] - box['width'] * 9 / 16) < 1, box
        bar = tabs.first.locator('xpath=ancestor::*[contains(@class,"tablist-wrapper")][1]').bounding_box()
        assert abs(box['y'] - bar['y'] - bar['height']) < 2
        if index == 0:
            tabs.nth(1).click()
            expect(video).to_have_js_property('paused', True)
            expect(video).to_have_js_property('currentTime', 0)
            tabs.first.click()
            expect(video).to_have_js_property('paused', False)
        video.evaluate('(v) => { v.currentTime = v.duration - 0.15 }')
        expect(video).to_have_js_property('ended', True)
        expect(tabs.nth(index)).to_have_attribute('aria-selected', 'true')
        expect(replay).to_be_visible()
        expect(replay).to_have_text(re.compile('重播|Replay'))
        replay.click()
        expect(video).to_have_js_property('ended', False)
        expect(video).to_have_js_property('paused', False)
        expect(replay).to_be_hidden()
    tabs.first.click()

with sync_playwright() as p:
    browser = p.chromium.launch(channel=os.environ.get('NICE_BROWSER_CHANNEL', 'chrome'), headless=True)
    page_errors = []
    def context(languages=None, saved=None, blocked=False, **kwargs):
        ctx = browser.new_context(**kwargs)
        ctx.on('page', lambda page: page.on('pageerror', lambda err: page_errors.append(f'{page.url}: {err}')))
        if languages:
            ctx.add_init_script('Object.defineProperty(navigator, "languages", {get: () => ' + json.dumps(languages) + '});')
        if blocked:
            ctx.add_init_script("Object.defineProperty(window, 'localStorage', {get(){throw new DOMException('Blocked','SecurityError')}}); Object.defineProperty(window, 'sessionStorage', {get(){throw new DOMException('Blocked','SecurityError')}});")
        elif saved:
            ctx.add_init_script('try { localStorage.setItem("nice-language", ' + json.dumps(json.dumps({'locale': saved, 'expiresAt': int(time.time()*1000)+86400000})) + '); } catch {}')
        return ctx

    cases = [
        (['zh-CN'], None, 'en', '/', 0),
        (['en-US', 'zh-CN'], None, 'en', '/', 0),
        (['zh-Hant'], None, 'en', '/zh-hant/', 0),
        (['en-GB'], None, 'zh-CN', '/en/', 0),
        (['zh-CN'], 'en', 'zh-CN', '/en/', 0),
        (['ja'], None, 'zh-CN', '/', 1),
        (['ja'], None, 'zh-Hant', '/zh-hant/', 1),
        (['ja'], None, 'en', '/en/', 1),
        (['ja'], None, None, '/', 1),
    ]
    for languages, saved, geo, expected, request_count in cases:
        ctx = context(languages, saved); hits = []
        ctx.route('**/api/locale', lambda route: (hits.append(1), route.fulfill(json={'locale': geo})))
        page = ctx.new_page(); page.goto(BASE + '/'); page.wait_for_url(BASE + expected); page.wait_for_load_state('networkidle')
        assert urlparse(page.url).path == expected and len(hits) == request_count, (languages, saved, page.url, hits)
        # Refresh and revisit from another document in the same session: no repeated auto-selection.
        if expected != '/':
            page.goto(BASE + '/', referer=BASE + expected); page.wait_for_load_state('networkidle')
            assert urlparse(page.url).path == '/'
        ctx.close()
    print('Homepage preference, browser ordering, geo fallback and repeat-visit scenarios passed.', flush=True)

    for path in ['/en/', '/zh-hant/', '/hardware/shim/', '/en/hardware/shim/', '/zh-hant/hardware/shim/']:
        ctx = context(['zh-CN'], saved='en'); hits = []
        ctx.route('**/api/locale', lambda route: (hits.append(1), route.fulfill(json={'locale':'zh-Hant'})))
        page=ctx.new_page();page.goto(BASE+path);page.wait_for_load_state('networkidle')
        assert urlparse(page.url).path == path and not hits
        ctx.close()

    # A slow response must not navigate after user input or after the timeout.
    for mode in ['interaction', 'manual', 'timeout', 'failure']:
        ctx = context(['ja']); page=ctx.new_page(); pending=[]
        if mode == 'failure': ctx.route('**/api/locale', lambda route: route.abort())
        else: ctx.route('**/api/locale', lambda route: pending.append(route))
        page.goto(BASE+'/', wait_until='domcontentloaded')
        page.wait_for_function("document.querySelector('button[data-open-modal]').disabled === false")
        if mode != 'failure':
            deadline=time.time()+5
            while not pending and time.time()<deadline: page.wait_for_timeout(20)
            assert pending
        if mode == 'interaction':
            page.keyboard.press('Tab'); pending[0].fulfill(json={'locale':'en'})
        elif mode == 'manual':
            page.locator('[data-language-select]').select_option('zh-Hant'); page.wait_for_url(BASE+'/zh-hant/')
            try: pending[0].fulfill(json={'locale':'en'})
            except Exception: pass  # The navigation may already have cancelled this request.
        elif mode == 'timeout':
            page.wait_for_timeout(1400)
            try: pending[0].fulfill(json={'locale':'en'})
            except Exception: pass
        page.wait_for_timeout(150)
        assert urlparse(page.url).path == ('/zh-hant/' if mode=='manual' else '/'), mode
        ctx.close()

    ctx=context(['zh-CN'], blocked=True);page=ctx.new_page();page.goto(BASE+'/')
    page.wait_for_load_state('networkidle');page.locator('[data-language-select]').select_option('en');page.wait_for_url(BASE+'/en/');ctx.close()
    print('Explicit URLs, slow geo, user interaction, failures and blocked storage passed.', flush=True)

    ctx=context(['zh-CN']);page=ctx.new_page()
    path='/wheels/roller-system/'; source=STATUS['wheels/roller-system']['anchors']
    page.goto(BASE+path+'?ref=language-test#'+source['zh-CN'][10]);page.wait_for_load_state('networkidle')
    for lang in ['en','zh-Hant','zh-CN']:
        page.locator('[data-language-select]').select_option(lang)
        page.wait_for_url(lambda url: urlparse(url).path == PREFIX[lang]+path)
        page.wait_for_load_state('networkidle')
        assert unquote(urlparse(page.url).fragment)==source[lang][10]
        assert urlparse(page.url).query=='ref=language-test'
    page.go_back();page.wait_for_load_state('networkidle')
    assert page.locator('[data-language-select]').input_value()=='zh-Hant'
    page.locator('[data-language-select]').focus();page.keyboard.press('Home');page.keyboard.press('Enter')
    ctx.close()

    ctx = context(['zh-CN'])
    page = ctx.new_page()
    page.goto(BASE + '/transmission/gear/')
    for width in (1324, 1104, 960, 959, 667):
        page.set_viewport_size({'width': width, 'height': 800})
        sidebar = page.locator('.right-sidebar-panel')
        compact = page.locator('mobile-starlight-toc')
        assert sidebar.is_visible() == (width >= 960)
        assert compact.locator('summary').is_visible() == (width < 960)
        if width < 960:
            compact.locator('summary').click()
            toc = compact
        else:
            toc = sidebar
            box = toc.bounding_box()
            article = page.locator('.sl-markdown-content').bounding_box()
            assert article['x'] + article['width'] <= box['x'] + 1
            assert box['x'] + box['width'] <= width + 1
        toc.get_by_role('link', name='中心距', exact=True).click()
        assert unquote(urlparse(page.url).fragment) == '中心距'
        if width < 960:
            expect(compact.locator('details')).not_to_have_attribute('open', '')
    ctx.close()

    paths=['/', '/transmission/gear/', '/transmission/timing-pulley/', '/hardware/tube-plugs/', '/structure/tube/', '/wheels/silicone-wheel/', '/wheels/roller-system/']
    for lang, prefix in PREFIX.items():
        for width, height in [(1440,900),(390,844),(320,568)]:
            mobile = width < 800
            for theme in ['light','dark']:
                ctx=context(['zh-CN'], saved=lang, viewport={'width':width,'height':height},
                            color_scheme=theme, is_mobile=mobile, has_touch=mobile)
                ctx.add_init_script('try { localStorage.setItem("starlight-theme", '+json.dumps(theme)+'); } catch {}')
                page=ctx.new_page()
                for path in paths:
                    page.goto(BASE+prefix+path);page.wait_for_load_state('networkidle')
                    assert page.locator('html').get_attribute('lang')==lang
                    select=page.locator('[data-language-select]');assert select.is_visible()
                    assert select.locator('option').all_text_contents()==['简体中文','繁體中文','English']
                    layout=page.evaluate("""() => ({overflow:document.documentElement.scrollWidth-innerWidth,
                      header:document.querySelector('.nice-header').getBoundingClientRect().bottom,
                      title:document.querySelector('h1').getBoundingClientRect().top})""")
                    assert layout['overflow']<=1 and layout['title']>=layout['header'], (lang,width,theme,path,layout)
                    if mobile:
                        assert page.locator('.site-title img').bounding_box()['width'] >= 54, (lang,width,theme,path)
                        controls = '.nice-language-control, nice-theme-toggle button, .nice-shop-link, button[data-open-modal]'
                        if path != '/':
                            controls += ', starlight-menu-button button'
                        boxes = page.locator(f'.site-title img, {controls}').evaluate_all(
                            '(elements) => elements.map(element => element.getBoundingClientRect().toJSON())'
                        )
                        boxes.sort(key=lambda box: box['left'])
                        assert boxes[0]['left'] >= 0 and boxes[-1]['right'] <= width
                        for left, right in zip(boxes, boxes[1:]):
                            assert left['right'] <= right['left'], (lang,width,theme,path,boxes)
                            assert abs(left['y'] + left['height']/2 - right['y'] - right['height']/2) <= 1, (
                                lang,width,theme,path,boxes
                            )
                    for href in page.locator('.nice-section-nav a').evaluate_all('(els)=>els.map(a=>a.getAttribute("href"))'):
                        assert href.startswith(prefix+'/')
                    if path=='/':
                        assert not page.locator('html').get_attribute('data-has-sidebar')
                        if width==1440:page.screenshot(path=str(OUT/f'{lang}-{width}-{theme}-home.png'))
                    elif mobile:
                        page.locator('starlight-menu-button button').click()
                        assert page.locator('starlight-menu-button').get_attribute('aria-expanded')=='true'
                        for href in page.locator('#starlight__sidebar a').evaluate_all('(els)=>els.map(a=>a.getAttribute("href"))'):
                            assert href.startswith(prefix+'/'+path.strip('/').split('/')[0]+'/'), (lang,path,href)
                        page.locator('starlight-menu-button button').click()
                    if path in ('/transmission/gear/', '/transmission/timing-pulley/', '/hardware/tube-plugs/', '/wheels/silicone-wheel/'):
                        article = page.locator('.sl-markdown-content').bounding_box()
                        center = article['x'] + article['width'] / 2
                        for panel in page.locator('variant-preview').all():
                            image = panel.locator('img').bounding_box()
                            wheel = panel.get_by_role('listbox').bounding_box()
                            assert abs(image['x'] + image['width'] / 2 - center) <= 1, (lang, width, path, image, article)
                            assert image['x'] + image['width'] <= wheel['x']
                            assert wheel['x'] + wheel['width'] <= article['x'] + article['width'] + 1
                    if path=='/transmission/gear/' and width==390 and theme=='light':
                        check_pending_gear_photo(page)
                        check_gear_previews(page)
                    if path=='/transmission/timing-pulley/' and width==390 and theme=='light':
                        check_pulley_previews(page)
                    if path=='/hardware/tube-plugs/' and width==390 and theme=='light':
                        check_tube_plug_previews(page)
                    if path=='/wheels/silicone-wheel/' and width==390 and theme=='light':
                        check_silicone_wheel_previews(page)
                    if path=='/wheels/roller-system/' and theme=='light' and width in (390, 1440):
                        check_assembly_steps(page)
                    if path=='/wheels/roller-system/' and width==1440 and theme=='light':
                        check_roller_configurator(page)
                    if path=='/wheels/roller-system/' and width==390:
                        assert '**' not in page.locator('.sl-markdown-content').inner_text(), 'unparsed Markdown emphasis'
                        page.screenshot(path=str(OUT/f'{lang}-{width}-{theme}-roller.png'))
                ctx.close()
        # Search must load the right Pagefind language bundle and return local-language URLs.
        ctx=context(['zh-CN'], saved=lang);page=ctx.new_page();page.goto(BASE+prefix+'/');page.wait_for_load_state('networkidle')
        page.locator('button[data-open-modal]').click()
        field=page.locator('.pagefind-ui__search-input');field.wait_for()
        field.fill({'en':'gear','zh-CN':'齿轮','zh-Hant':'齒輪'}[lang])
        results=page.locator('.pagefind-ui__result-link');results.first.wait_for(timeout=15000)
        hrefs=results.evaluate_all('(els)=>els.map(a=>a.getAttribute("href"))')
        for href in hrefs:
            assert urlparse(href).path.startswith(prefix+'/')
            if lang=='zh-CN': assert not urlparse(href).path.startswith(('/en/','/zh-hant/'))
        ctx.close()
        print(f'{lang}: desktop/mobile × light/dark × {len(paths)} pages, menus and search passed.', flush=True)

    assert not page_errors, page_errors
    browser.close()
print(f'Browser acceptance passed. Screenshots: {OUT}', flush=True)
