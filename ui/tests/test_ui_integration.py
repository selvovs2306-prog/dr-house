"""UI integration against the real team engine; no Streamlit server is started.
Проверки UI на настоящем движке команды, без запуска браузера.
"""
import ast
import importlib
import runpy
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / 'ui'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(UI))
from api import store

class StopRender(Exception):
    pass

class Session(dict):
    def __getattr__(self, name):
        return self[name]

    def __setattr__(self, name, value):
        self[name] = value

class Context:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

class StreamlitStub(types.ModuleType):
    def __init__(self):
        super().__init__('streamlit')
        self.session_state = Session()
        self.selected = 'preview_ranking'
        self.rendered = []
        self.buttons = {}
        self.input_mode = 'Demo cases'
        self.form_submitted = False
        self.clicked = None
        self.components = types.ModuleType('streamlit.components')
        self.components.v1 = types.ModuleType('streamlit.components.v1')
        self.components.v1.html = lambda *args, **kw: None

    def radio(self, *args, **kw):
        return self.input_mode

    def form(self, *args, **kw):
        return Context()

    def text_area(self, label, value, key, **kw):
        return self.session_state.setdefault(key, value)

    def date_input(self, label, value, key, **kw):
        return self.session_state.setdefault(key, value)

    def form_submit_button(self, *args, **kw):
        return self.form_submitted

    def set_page_config(self, **kw):
        pass

    def markdown(self, text, **kw):
        self.rendered.append(text)

    caption = markdown
    warning = markdown
    error = markdown

    def stop(self):
        raise StopRender()

    def columns(self, sizes):
        return [Context() for _ in range(sizes if isinstance(sizes, int) else len(sizes))]

    def container(self, **kw):
        return Context()

    def expander(self, *args):
        return Context()

    def selectbox(self, label, options, **kw):
        self.assert_selected = self.selected in options
        return self.selected

    def button(self, text, **kw):
        self.buttons[kw['key']] = (kw.get('on_click'), kw.get('args', ()))
        return kw['key'] == self.clicked

class LiveUITests(unittest.TestCase):
    def setUp(self):
        self.st = StreamlitStub()
        self.st.selected = 'atropine_01'
        self.modules = patch.dict(sys.modules, {
            'streamlit': self.st,
            'streamlit.components': self.st.components,
            'streamlit.components.v1': self.st.components.v1,
        })
        self.modules.start()
        self.env = patch.dict('os.environ', {'DR_HOUSE_API_URL': ''})
        self.env.start()
        sys.modules.pop('backend', None)
        self.backend = importlib.import_module('backend')
        for case in store.list_cases():
            store.reset(case['id'])

    def tearDown(self):
        for case in store.list_cases():
            store.reset(case['id'])
        self.env.stop()
        self.modules.stop()
        sys.modules.pop('backend', None)

    def render(self):
        self.st.rendered.clear()
        self.st.buttons.clear()
        return runpy.run_path(str(UI/'app.py'))

    def test_all_real_cases_reveal_and_reset(self):
        for case in store.list_cases():
            cid = case['id']
            self.st.selected = cid
            expected = store.board(cid)
            ns = self.render()
            self.assertEqual(ns['data'], expected)
            self.assertFalse(any('UI PREVIEW' in s for s in self.st.rendered))
            pending = expected['case']['hidden_available']
            if pending:
                callback, args = self.st.buttons['add']
                callback(*args)
                ns = self.render()
                self.assertTrue(ns['data']['case']['revealed'])
                self.assertTrue(any("class='new-label'>NEW" in s for s in self.st.rendered))
                previous = ns['previous_ranks']
                for idx, h in enumerate(ns['result']['hypotheses'],1):
                    if h['disease'] in previous and idx <= 4:
                        self.assertTrue(any(f"Rank {previous[h['disease']]:02} → {idx:02}" in s for s in self.st.rendered))
            callback, args = self.st.buttons['reset']
            callback(*args)
            self.assertEqual(self.render()['data'], expected)

    def test_absent_signs_and_safe_evidence(self):
        checked = 0
        for case in store.list_cases():
            self.st.selected = case['id']
            ns = self.render()
            for item in ns['case']['findings']:
                if item.get('present') is False:
                    self.assertTrue(ns['item_label'](item['id']).startswith('No '))
                    checked += 1
            formatted = ns['evidence_html']('<script>alert(1)</script> 2026-11-10')
            self.assertNotIn('<script>', formatted)
            self.assertIn('&lt;script&gt;', formatted)
            self.assertIn('10 Nov 2026', formatted)
        self.assertGreater(checked, 0)

    def test_live_doctor_note_review_and_board(self):
        self.st.input_mode = "Doctor's note"
        self.st.session_state['doctor_note_text'] = 'tachycardia, blurred vision, fever, dry skin, confusion'
        self.st.form_submitted = True
        with self.assertRaises(StopRender):
            self.render()
        parsed = self.st.session_state['doctor_note_review']['parsed']
        self.assertEqual(len(parsed['findings']), 5)
        self.st.form_submitted = False
        self.st.clicked = 'open_custom_board'
        ns = self.render()
        self.assertEqual(ns['case']['id'], 'doctor_note')
        self.assertEqual(ns['case']['findings'], parsed['findings'])
        self.assertTrue(ns['result']['hypotheses'])
        self.assertTrue(any('Custom patient' in s for s in self.st.rendered))
        self.st.clicked = None
        self.st.session_state['doctor_note_text'] = 'updated text'
        with self.assertRaises(StopRender):
            self.render()
        self.assertTrue(any('has changed' in s for s in self.st.rendered))

    def test_http_text_adapter_contract(self):
        with patch.object(self.backend, 'MODE', 'http'), patch.object(self.backend, '_http', return_value={'ok': True}) as http:
            self.backend.parse_text('note')
            http.assert_called_with('POST', '/parse-text', {'text': 'note'})
            self.backend.diagnose_custom({'id': 'custom'}, ['viral_infection'])
            http.assert_called_with('POST', '/diagnose/custom', {'case': {'id': 'custom'}, 'hypotheses': ['viral_infection']})

    def test_bad_custom_case_has_readable_backend_error(self):
        with self.assertRaises(self.backend.BackendError):
            self.backend.diagnose_custom({'id': 'invalid'})


if __name__ == '__main__':
    unittest.main()
