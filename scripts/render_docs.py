#!/usr/bin/env python3
"""Render the owned README and static Pages site from one project description."""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = json.loads((ROOT / 'project.json').read_text(encoding='utf-8'))
E = html.escape

CSS = '''
:root{color-scheme:dark;--bg:#141915;--surface:#1d241e;--text:#e9eee4;--muted:#bbc5b5;--line:#3a463a;--accent:#d8b67a;font-family:Georgia,"Times New Roman",serif;background:var(--bg);color:var(--text);font-size:18px;line-height:1.6}*{box-sizing:border-box}body{margin:0}a{color:var(--accent);text-underline-offset:.2em}a:focus-visible,summary:focus-visible,pre:focus-visible{outline:2px solid var(--accent);outline-offset:5px}.wrap{max-width:1160px;margin:auto;padding-inline:clamp(20px,5vw,64px)}header{border-bottom:1px solid var(--line)}header .wrap{display:flex;align-items:center;justify-content:space-between;gap:24px;padding-block:22px}header a{text-decoration:none}nav{display:flex;flex-wrap:wrap;gap:8px 24px;font:15px/1.5 system-ui,sans-serif}.brand{font:600 19px/1.5 system-ui,sans-serif;letter-spacing:.04em}.hero{padding-block:72px 48px}.eyebrow{font:600 13px/1.5 system-ui,sans-serif;text-transform:uppercase;letter-spacing:.16em;color:var(--accent)}h1{font-size:clamp(42px,6.6vw,82px);font-weight:400;line-height:1.04;letter-spacing:-.035em;margin:22px 0 28px}h1 span{display:block;color:var(--accent)}.lead{max-width:760px;font-size:clamp(21px,2.4vw,27px);line-height:1.5}.facts{font:15px/1.7 system-ui,sans-serif;color:var(--muted);max-width:78ch}.toc{padding-block:24px;border-block:1px solid var(--line)}section{padding-block:42px;border-bottom:1px solid var(--line);scroll-margin-top:24px}h2{font-size:clamp(27px,3vw,39px);line-height:1.2;font-weight:400;margin:0 0 24px}h3{font-size:23px;font-weight:400;margin-top:32px}.prose{max-width:82ch}.prose p{margin-block:0 20px}.prose li{margin-block:10px}.status{border-inline-start:3px solid var(--accent);padding:10px 24px;background:var(--surface);font:16px/1.7 system-ui,sans-serif;max-width:900px}.table-scroll{overflow:auto;max-width:100%;margin-top:24px}table{width:100%;border-collapse:collapse;font:15px/1.6 system-ui,sans-serif}caption{text-align:left;color:var(--muted);padding-bottom:12px}th,td{text-align:left;vertical-align:top;padding:15px 20px 15px 0;border-bottom:1px solid var(--line)}thead th{color:var(--accent);font-weight:500}th:first-child{min-width:180px;width:25%}td:nth-child(2){min-width:130px}td:last-child{min-width:270px}pre{overflow:auto;padding:20px;background:#0e120f;border:1px solid var(--line);font:13px/1.7 ui-monospace,monospace;white-space:pre}code{font: .84em/1.5 ui-monospace,monospace}footer{padding-block:36px 48px;color:var(--muted);font:14px/1.7 system-ui,sans-serif}.skip{position:absolute;left:20px;top:-100px;background:var(--bg);padding:12px}.skip:focus{top:12px}.small{font-size:15px;color:var(--muted)}@media(max-width:600px){header .wrap{align-items:flex-start;flex-direction:column;gap:12px}.hero{padding-block:48px 32px}section{padding-block:32px}table{font-size:14px}th:first-child{min-width:150px}.status{padding:10px 16px}}
'''


def md():
    out = ['# ' + P['title'], '', P['lead'], '',
           '**Версия состава:** ' + P['revision'] + '. **Основа:** ' + P['game_version'] + '.', '',
           '**Состояние:** ' + P['status'], '',
           '[Каталог всех проектов Simundis](https://simundis.com/vanilla-plus/) · '
           '[Страница проекта](' + P['website'] + ') · [Манифест](manifest/components.json)', '',
           '## Состав', '', '| Дополнение | Закреплённая версия | Что меняет |',
           '| --- | --- | --- |']
    for c in P['components']:
        out.append('| [' + c['name'] + '](' + c['url'] + ') | ' + c['version'] + ' | ' + c['role'] + ' |')
    for section in P['sections']:
        out += ['', '## ' + section['title'], '']
        out += [part + '\n' for part in section.get('paragraphs', [])]
        if section.get('items'):
            out += [str(i + 1) + '. ' + item for i, item in enumerate(section['items'])]
        if section.get('code'):
            out += ['', '```' + section.get('language', 'text'), section['code'].rstrip(), '```']
    out += ['', '## Источники и права', '',
            'Авторские страницы каждого дополнения приведены в таблице состава. '
            'Основания выбора, совместимость и отложенные варианты — [в исследовании](docs/RESEARCH.md). '
            'Авторы, границы наших переводов и условия распространения — [в кредите](docs/CREDITS.md).', '',
            'В этом репозитории нет платной игры, личных сохранений, игровых DLL, Steam-учётных данных '
            'или зеркала сторонних модов. Исходные пакеты получает владелец игры через авторские страницы. '
            'Лицензия MIT распространяется на наши инструменты и материалы; права авторов дополнений сохраняются.', '',
            'Страница и этот README собраны из `project.json` командой `python3 scripts/render_docs.py`.', '']
    return '\n'.join(out)


def page():
    nav = '<a href="#composition">Состав</a>' + ''.join('<a href="#' + E(s['id']) + '">' + E(s['title']) + '</a>' for s in P['sections'])
    rows = ''.join('<tr><th scope="row"><a href="' + E(c['url'], quote=True) + '">' + E(c['name']) + '</a></th><td>' + E(c['version']) + '</td><td>' + E(c['role']) + '</td></tr>' for c in P['components'])
    content = []
    for section in P['sections']:
        body = ''.join('<p>' + E(x) + '</p>' for x in section.get('paragraphs', []))
        if section.get('items'):
            body += '<ol>' + ''.join('<li>' + E(x) + '</li>' for x in section['items']) + '</ol>'
        if section.get('code'):
            body += '<pre tabindex="0"><code>' + E(section['code']) + '</code></pre>'
        content.append('<section id="' + E(section['id']) + '"><h2>' + E(section['title']) + '</h2><div class="prose">' + body + '</div></section>')
    structured = {'@context': 'https://schema.org', '@type': 'WebPage', 'name': P['title'],
                  'url': P['website'], 'inLanguage': 'ru', 'dateModified': P['date'], 'description': P['lead']}
    return '<!doctype html>\n<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + E(P['title']) + ' · Simundis</title><meta name="description" content="' + E(P['lead'], quote=True) + '"><link rel="canonical" href="' + E(P['website'], quote=True) + '"><link rel="stylesheet" href="style.css"><script type="application/ld+json">' + json.dumps(structured, ensure_ascii=False).replace('<', '\\u003c') + '</script></head><body><a class="skip" href="#content">К содержанию</a><header><div class="wrap"><a class="brand" href="https://simundis.com/vanilla-plus/">SIMUNDIS / ИГРЫ</a><nav aria-label="Проект"><a href="' + E(P['repository'], quote=True) + '">GitHub и исходники</a><a href="https://simundis.com/vanilla-plus/">Все сборки</a></nav></div></header><main id="content" class="wrap"><div class="hero"><p class="eyebrow">' + E(P['eyebrow']) + '</p><h1>' + E(P['game']) + '<span>Vanilla+ RU</span></h1><p class="lead">' + E(P['lead']) + '</p><p class="facts">' + E(P['game_version']) + ' · ' + str(len(P['components'])) + ' компонентов · ' + E(P['revision']) + '</p><p class="status">' + E(P['status']) + '</p></div><nav class="toc" aria-label="Содержание">' + nav + '</nav><section id="composition"><h2>Что входит в сборку</h2><p class="prose">' + E(P['composition_note']) + '</p><div class="table-scroll" tabindex="0" role="region" aria-label="Состав дополнений"><table><caption>Названия ведут на авторские страницы</caption><thead><tr><th scope="col">Дополнение</th><th scope="col">Версия</th><th scope="col">Назначение</th></tr></thead><tbody>' + rows + '</tbody></table></div></section>' + ''.join(content) + '<section id="sources"><h2>Исходники и авторы</h2><div class="prose"><p>Пакеты дополнений получают через авторские страницы в таблице. В репозитории хранятся состав, настройки, наши переводческие изменения и проверяющие инструменты.</p><p><a href="' + E(P['repository'], quote=True) + '/blob/main/docs/RESEARCH.md">Почему выбран этот состав</a> · <a href="' + E(P['repository'], quote=True) + '/blob/main/docs/CREDITS.md">Авторы и права</a> · <a href="' + E(P['repository'], quote=True) + '/blob/main/manifest/components.json">Точный манифест</a></p></div></section></main><footer class="wrap">Simundis · ' + E(P['date']) + '<br>Игра и сторонние дополнения принадлежат своим авторам. Общая полнота перевода и прибавка FPS не заявляются измеренными.</footer></body></html>\n'


(ROOT / 'README.md').write_text(md(), encoding='utf-8')
site = ROOT / 'site'; site.mkdir(exist_ok=True)
(site / 'index.html').write_text(page(), encoding='utf-8')
(site / 'style.css').write_text(CSS.strip() + '\n', encoding='utf-8')
(site / 'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: ' + P['website'] + 'sitemap.xml\n', encoding='utf-8')
(site / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>' + E(P['website']) + '</loc><lastmod>' + P['date'] + '</lastmod></url></urlset>\n', encoding='utf-8')
print(json.dumps({'project': P['title'], 'components': len(P['components']), 'html_bytes': (site / 'index.html').stat().st_size}, ensure_ascii=False))
