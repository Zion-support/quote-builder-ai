import importlib.util
import json
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('renderer', ROOT/'scripts/render.py')
renderer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(renderer)

class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.feed(text)
    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
    def all(self, tag):
        return [a for t, a in self.tags if t == tag]

class Pages(unittest.TestCase):
    def test_complete_static_language_journeys_and_shared_engine(self):
        for locale, c in renderer.LOCALES.items():
            path = ROOT/('index.html' if locale == 'en' else locale+'/index.html')
            source = path.read_text()
            self.assertEqual(source, renderer.render(locale))
            p = Page(source)
            self.assertEqual(p.all('html')[0]['lang'], c['lang'])
            self.assertEqual(len(p.all('h1')), 1)
            self.assertEqual(len(p.all('main')), 1)
            ids = [a['id'] for _,a in p.tags if 'id' in a]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertEqual([a['href'] for a in p.all('link') if a.get('rel')=='canonical'], [renderer.ORIGIN+renderer.route(locale)])
            alternates = {a['hreflang']: a['href'] for a in p.all('link') if a.get('rel')=='alternate'}
            self.assertEqual(len(alternates), 6)
            for target, details in renderer.LOCALES.items():
                self.assertEqual(alternates[details['lang']], renderer.ORIGIN+renderer.route(target))
                self.assertIn(renderer.route(target), [a.get('href') for a in p.all('a')])
            selected = [a for a in p.all('a') if a.get('aria-current')=='page']
            self.assertEqual([a['href'] for a in selected], [renderer.route(locale)])
            self.assertIn(renderer.links(locale)['home'], [a.get('href') for a in p.all('a')])
            for a in p.all('a'):
                if a.get('href','').startswith('#'):
                    self.assertIn(a['href'][1:], ids)
            self.assertEqual([a['src'] for a in p.all('script') if 'src' in a], ['/quote-builder-ai/assets/quote.js?v=20261031'])
            for control in p.all('input')+p.all('textarea')+p.all('select'):
                self.assertIn(control['id'], [a.get('for') for a in p.all('label')])
                for description in control.get('aria-describedby','').split():
                    self.assertIn(description, ids)
                self.assertNotIn('name', control)  # no accidental form transmission
            for id, _, _ in c['costs']:
                control = next(a for a in p.all('input') if a.get('id')==id)
                self.assertNotIn('value', control)  # no assumed supplier rates
            self.assertFalse(p.all('iframe'))
            self.assertIn('disabled', next(a for a in p.all('button') if a['id']=='calculate'))
            self.assertIn('data-release="service-cost-planner-2026-10-31-v1"', source)

    def test_all_copy_keys_match_and_visible_body_is_translated(self):
        base = renderer.LOCALES['en']
        for locale, content in renderer.LOCALES.items():
            self.assertEqual(set(content), set(base))
            self.assertEqual([x[0] for x in content['costs']], ['supplier','labor','equipment','tax','travel','freight','import','other'])
            self.assertEqual(len(content['steps']), 4)
            if locale != 'en':
                for key in ['h1','lead','privacy','formError','reviewed','draft','footer','formula','markupHelp','noscript']:
                    self.assertNotEqual(content[key], base[key])

    def test_planner_links_back_to_its_exact_localized_catalog_card(self):
        labels = {
            'en': 'Find this planner in the app catalog',
            'pt': 'Ver este planejador no catálogo de apps',
            'es': 'Ver este planificador en el catálogo de apps',
            'fr': 'Voir cet outil dans le catalogue d’applications',
            'de': 'Diesen Planer im App-Katalog ansehen',
        }
        for locale, label in labels.items():
            with self.subTest(locale=locale):
                source = renderer.render(locale)
                expected = f'/zion-app-network/projects-{locale}.html#p-quote-builder-ai'
                self.assertEqual([a for a in Page(source).all('a') if a.get('href') == expected], [{'href': expected}])
                related = source.split('aria-labelledby="related-title"', 1)[1].split('</section>', 1)[0]
                self.assertIn(f'<a href="{expected}">{label}</a>', related)

    def test_quote_checklist_opens_the_precise_same_language_section(self):
        suffixes = {'en': '', 'pt': '-pt-br', 'es': '-es', 'fr': '-fr', 'de': '-de'}
        for locale, suffix in suffixes.items():
            with self.subTest(locale=locale):
                source = renderer.render(locale)
                section = source.split('aria-labelledby="related-title"', 1)[1].split('</section>', 1)[0]
                expected = f'/zion-app-network/datacenter-service-request-guide-2026{suffix}.html#prepare-quote'
                links = Page(section).all('a')
                self.assertEqual(links[0], {'href': expected, 'hreflang': renderer.LOCALES[locale]['lang']})
                unchanged = ['operations', 'finops']
                self.assertEqual(links[1:3], [{'href': renderer.links(locale)[key]} for key in unchanged])
                lang = renderer.LOCALES[locale]['lang']
                self.assertEqual(links[3], {'href': f'/{locale}/discovery/#dq', 'lang': lang, 'hreflang': lang})
                self.assertEqual(links[4:], [{'href': renderer.links(locale)['project']}])
                self.assertEqual(len(Page(section).all('article')), 4)
                urls = [a['href'] for a in Page(source).all('a') if 'datacenter-service-request-guide-2026' in a['href']]
                self.assertEqual(urls, [expected])

    def test_all_discovery_links_open_the_native_questionnaire(self):
        for locale, content in renderer.LOCALES.items():
            with self.subTest(locale=locale):
                source = renderer.render(locale)
                expected = f'/{locale}/discovery/#dq'
                self.assertEqual(renderer.links(locale)['discovery'], expected)
                discovery = [a for a in Page(source).all('a')
                             if '/discovery/' in a.get('href', '')]
                lang = content['lang']
                self.assertEqual(discovery, [{'href': expected, 'lang': lang, 'hreflang': lang}] * 3)
                self.assertNotIn('href="/discovery/"', source)

    def test_documented_supplier_scope_example_and_native_link(self):
        suffixes = {'en': '', 'pt': 'index-pt-br.html', 'es': 'index-es.html', 'fr': 'index-fr.html', 'de': 'index-de.html'}
        for locale, suffix in suffixes.items():
            with self.subTest(locale=locale):
                c = renderer.LOCALES[locale]
                source = renderer.render(locale)
                example = source.split('<div class="example">', 1)[1].split('</div>', 1)[0]
                expected = '/ai-procurement-copilot/' + suffix + '#scope-example'
                self.assertEqual([a for a in Page(example).all('a')], [
                    {'id': 'procurement-scope-link', 'href': expected, 'lang': c['lang'], 'hreflang': c['lang']}])
                self.assertEqual([a for a in Page(source).all('a') if a.get('href', '').startswith('/ai-procurement-copilot/')], Page(example).all('a'))
                self.assertIn('<p id="supplier-comparison">' + renderer.esc(c['comparisonText']), example)
                self.assertIn('800', c['comparisonText'])
                self.assertIn('900', c['comparisonText'])
                self.assertIn(renderer.esc(c['comparisonLink']), example)
                self.assertEqual(len(Page(source).all('a')), 23)
                if locale != 'en':
                    self.assertNotEqual(c['comparisonText'], renderer.LOCALES['en']['comparisonText'])
                    self.assertNotEqual(c['comparisonLink'], renderer.LOCALES['en']['comparisonLink'])

    def test_same_locale_related_links_and_no_external_runtime(self):
        for locale in renderer.LOCALES:
            p = Page(renderer.render(locale))
            hrefs = {a.get('href') for a in p.all('a')}
            for url in renderer.links(locale).values():
                self.assertIn(url, hrefs)
        runtime = (ROOT/'assets/quote.js').read_text()
        for forbidden in ['fetch(', 'XMLHttpRequest', 'localStorage', 'sessionStorage', 'innerHTML']:
            self.assertNotIn(forbidden, runtime)

if __name__ == '__main__':
    unittest.main()
