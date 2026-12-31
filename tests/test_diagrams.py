"""Testy Documentation Diagrams Engine i słownika statusów skilla flowkit-client-pt-prd-writer.
Uruchom: python -m unittest tests/test_diagrams.py
"""
import argparse
import importlib.util
import re
import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "flowkit-client-pt-prd-writer"
FIXTURES = ROOT / "tests" / "fixtures" / "diagrams"
sys.path.insert(0, str(SKILL / "scripts"))

import check_client_version as client  # noqa: E402
import check_status_labels as labels  # noqa: E402
import diagram_core as core  # noqa: E402
import generate_diagram as gen  # noqa: E402
import export_diagram as exp  # noqa: E402
import insert_diagrams as ins  # noqa: E402
import sample_screen as smp  # noqa: E402
import validate_diagram as val  # noqa: E402

HAS_PILLOW = importlib.util.find_spec("PIL") is not None
HAS_DOCX = importlib.util.find_spec("docx") is not None
WORKING_DOC = '# Zmiana formularza\n\n## Streszczenie\n\nZmiana dotyczy formularza zamówienia (SRC-001). Termin DO POTWIERDZENIA (OPEN-002).\n\n| ID | Wymaganie | Priorytet | Źródło |\n|---|---|---|---|\n| FR-001 | Walidacja pola e-mail | Wysoki | SRC-001, src/Orders/Form.cs:42 |\n'
CLEAN_DOC = '# Zmiana formularza\n\n## Streszczenie\n\nZmiana dotyczy walidacji formularza zamówienia.\n\n## Wymagania\n\n| ID | Wymaganie | Priorytet |\n|---|---|---|\n| FR-001 | Walidacja pola e-mail | Wysoki |\n| FR-002 | Komunikat błędu | Do ustalenia (K-01) |\n\n## Założenia realizacji\n\nAkceptacja tego dokumentu w całości oznacza zatwierdzenie poniższych założeń. Rozwiązanie zostanie zrealizowane zgodnie z nimi, bez osobnego potwierdzania każdego punktu.\n\n| Nr | Założenie | Czego dotyczy | Jak sprawdzimy przy odbiorze |\n|---|---|---|---|\n| Z-01 | Komunikat brzmi: „Podaj poprawny adres e-mail”. | K-01, FR-002 | Komunikat widoczny pod polem |\n\n## Kwestie do wyjaśnienia\n\n| Nr | Kwestia | Czego dotyczy | Potrzebna decyzja lub informacja | Kto decyduje |\n|---|---|---|---|---|\n| K-01 | Treść komunikatu | FR-002 | Brzmienie komunikatu o błędnym adresie | Do wskazania |\n'


def fixture(name):
    return core.load_model(next(FIXTURES.glob(f"{name}-*.yaml")))


def tiny_png(path, width=2400, height=1200):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    raw = zlib.compress(b"".join(b"\x00" + b"\xff" * 3 for _ in range(1)))
    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", raw) + chunk(b"IEND", b"")
    # Deklarowany rozmiar jest podmieniany, bo testy sprawdzają tylko skalowanie w dokumencie.
    png = png[:16] + struct.pack(">II", width, height) + png[24:]
    path.write_bytes(png)


class TestModel(unittest.TestCase):

    def test_all_fixture_models_render_without_issues(self):
        for path in sorted(FIXTURES.glob("D-*.yaml")):
            model = core.load_model(path)
            self.assertEqual(core.validate_model(model), [], path.name)
            canvas, issues = gen.render(model)
            self.assertEqual(issues, [], path.name)
            svg = canvas.to_svg(model)
            self.assertIn('role="img"', svg)
            self.assertIn("<title", svg)
            self.assertIn("<desc", svg)

    def test_skill_template_model_is_valid(self):
        model = core.load_model(SKILL / "templates" / "diagram-model.yaml")
        self.assertEqual(core.validate_model(model), [])
        self.assertEqual(gen.render(model)[1], [])

    def test_every_declared_type_has_a_layout(self):
        declared = {t for types, _ in gen.LAYOUTS for t in types}
        self.assertEqual(declared, core.DIAGRAM_TYPES)

    def test_element_without_source_is_rejected(self):
        model = fixture("D-01")
        del model["nodes"][0]["source"]
        self.assertTrue(any("source" in e for e in core.validate_model(model)))

    def test_unknown_direction_is_not_drawn(self):
        model = fixture("D-01")
        model["connections"][0]["direction"] = "unknown"
        self.assertTrue(any("remarks" in e for e in core.validate_model(model)))

    def test_only_confirmed_elements_can_be_drawn(self):
        for ref in ("OPEN-001", "ASSUMPTION-001"):
            model = fixture("D-01")
            model["nodes"][0]["source"] = ref
            self.assertTrue(any("remarks" in e for e in core.validate_model(model)), ref)

    def test_uncertain_wording_is_rejected_on_image(self):
        for text in ("DO POTWIERDZENIA", "Do ustalenia", "termin do uzgodnienia", "Nieokreślony system", "TBD"):
            model = fixture("D-01")
            model["nodes"][0]["label"] = text
            self.assertTrue(core.validate_model(model), text)

    def test_image_has_no_uncertainty_styling_or_remarks(self):
        for name in ("D-06", "D-07"):
            model = fixture(name)
            self.assertEqual(core.validate_model(model), [], name)
            canvas, issues = gen.render(model)
            self.assertEqual(issues, [], name)
            svg = canvas.to_svg(model).casefold()
            self.assertNotIn("stroke-dasharray", svg)
            self.assertNotIn("do potwierdzenia", svg)
            self.assertNotIn("materiały nie", svg)

    def test_missing_direction_cannot_hide_as_none(self):
        model = fixture("D-01")
        model["connections"][0]["direction"] = "none"
        self.assertTrue(any("remarks" in e for e in core.validate_model(model)))

    def test_tbd_label_is_rejected(self):
        model = fixture("D-01")
        model["nodes"][0]["label"] = "TBD"
        self.assertTrue(core.validate_model(model))

    def test_final_mode_rejects_working_markers_in_remarks(self):
        model = fixture("D-07")
        self.assertEqual(core.validate_model(model, "final"), [])
        model["remarks"][0]["text"] = "Termin DO POTWIERDZENIA"
        self.assertTrue(core.validate_model(model, "final"))

    def test_confirmed_model_is_clean_in_final_mode(self):
        model = fixture("D-01")
        self.assertEqual(core.validate_model(model, "final"), [])
        self.assertNotRegex(gen.render(model)[0].to_svg(model), r"(SRC|OPEN|ASSUMPTION)-\d{3}")

    def test_node_missing_from_document_is_reported(self):
        model = fixture("D-01")
        model["nodes"].append({"id": "x", "label": "Serwer OAuth2", "type": "service", "source": "SRC-001"})
        text = (FIXTURES / "document.md").read_text(encoding="utf-8")
        self.assertTrue(any("Serwer OAuth2" in e for e in val.check_against_document(model, text, "working")))

    def test_oversized_diagram_is_refused_not_degraded(self):
        model = fixture("D-01")
        model["groups"] = []
        model["nodes"] = [{"id": f"n{i}", "label": f"Komponent numer {i}", "type": "service", "source": "SRC-001"}
                          for i in range(12)]
        model["connections"] = []
        _canvas, issues = gen.render(model)
        self.assertTrue(any("podziel" in i for i in issues))

    def test_dense_diagram_with_cycle_and_long_edges_stays_valid(self):
        model = fixture("D-02")
        model["connections"] += [
            {"from": "o", "to": "v", "label": "Ponowna weryfikacja", "source": "SRC-001"},
            {"from": "s", "to": "k", "label": "Wycofanie", "source": "SRC-001"},
        ]
        self.assertEqual(gen.render(model)[1], [])

    def test_themes_and_brand_keep_contrast(self):
        for theme in sorted(core.THEMES):
            model = deepcopy(fixture("D-01"))
            model["output"] = {"theme": theme, "accent": "#FFD9D0"}
            self.assertEqual(val.check_theme(model), [], theme)
            self.assertEqual(gen.render(model)[1], [], theme)


class TestScreenMockup(unittest.TestCase):

    def mockup(self):
        return deepcopy(fixture("D-08"))

    def new_field(self, model):
        return next(n for n in model["nodes"] if n.get("status") == "new")

    def errors(self, model):
        return " ".join(core.validate_model(model))

    def test_skill_template_mockup_is_valid_and_renders(self):
        model = core.load_model(SKILL / "templates" / "screen-mockup-model.yaml")
        self.assertEqual(core.validate_model(model), [])
        self.assertEqual(gen.render(model)[1], [])

    def test_new_and_changed_elements_are_marked_with_requirement(self):
        model = self.mockup()
        canvas, issues = gen.render(model)
        self.assertEqual(issues, [])
        svg = canvas.to_svg(model)
        self.assertIn("Nowe · FR-007", svg)
        self.assertIn("Zmiana · FR-008", svg)
        self.assertNotIn(core.PROPOSAL_TEXT, svg)

    def test_new_element_needs_requirement_and_placement_origin(self):
        model = self.mockup()
        node = self.new_field(model)
        del node["requirement"], node["placement"]
        errors = self.errors(model)
        self.assertIn("wymaga 'requirement'", errors)
        self.assertIn("wymaga 'placement'", errors)

    def test_proposal_needs_assumption_and_caption(self):
        model = self.mockup()
        node = self.new_field(model)
        node["placement"] = "proposed"
        errors = self.errors(model)
        self.assertIn("ASSUMPTION-NNN", errors)
        self.assertIn(core.PROPOSAL_TEXT, errors)
        node["placement_source"] = "ASSUMPTION-002"
        model["caption"] += f". {core.PROPOSAL_TEXT}"
        self.assertEqual(core.validate_model(model), [])
        canvas, issues = gen.render(model)
        self.assertEqual(issues, [])
        self.assertIn(core.PROPOSAL_TEXT, canvas.to_svg(model))

    def proposal(self, model):
        node = self.new_field(model)
        node.update(placement="proposed", placement_source="ASSUMPTION-002", source="ASSUMPTION-002")
        model["caption"] += f". {core.PROPOSAL_TEXT}"
        return node

    def test_proposed_new_element_may_come_from_assumption(self):
        model = self.mockup()
        self.proposal(model)
        self.assertEqual(core.validate_model(model), [])
        self.assertEqual(gen.render(model)[1], [])

    def test_unknowns_and_existing_elements_stay_confirmed_only(self):
        model = self.mockup()
        self.proposal(model)["source"] = "OPEN-001"
        self.assertIn("potwierdzone SRC-NNN", self.errors(model))
        model = self.mockup()
        model["nodes"][0]["source"] = "ASSUMPTION-001"
        self.assertIn("potwierdzone SRC-NNN", self.errors(model))
        model = self.mockup()
        node = self.new_field(model)
        node.update(source="ASSUMPTION-002")
        self.assertIn("potwierdzone SRC-NNN", self.errors(model))

    def test_new_section_from_assumption_holds_only_proposed_elements(self):
        model = self.mockup()
        node = self.proposal(model)
        model["groups"].append({"id": "nowa", "label": "Nowa sekcja", "columns": 1, "source": "ASSUMPTION-002"})
        node["group"] = "nowa"
        self.assertEqual(core.validate_model(model), [])
        model["nodes"][0]["group"] = "nowa"
        self.assertIn("groups 'nowa'", self.errors(model))

    def test_marked_or_described_place_needs_confirmed_source(self):
        model = self.mockup()
        self.new_field(model)["placement_source"] = "ASSUMPTION-001"
        self.assertIn("SRC-NNN", self.errors(model))

    def test_existing_element_cannot_carry_requirement_or_connections(self):
        model = self.mockup()
        model["nodes"][0]["requirement"] = "FR-001"
        model["connections"] = [{"from": "nip", "to": "data", "source": "SRC-005"}]
        errors = self.errors(model)
        self.assertIn("element istniejący", errors)
        self.assertIn("nie ma połączeń", errors)

    def test_layout_types_and_table_columns_are_checked(self):
        model = self.mockup()
        model["nodes"][0]["type"] = "service"
        next(n for n in model["nodes"] if n["type"] == "table").pop("attributes")
        model["groups"][0]["columns"] = 5
        errors = self.errors(model)
        for expected in ("nieznany typ 'service'", "listy kolumn", "'columns' musi być liczbą 1-3"):
            self.assertIn(expected, errors)

    def test_existing_screen_labels_come_from_screenshot_not_document(self):
        text = (FIXTURES / "document.md").read_text(encoding="utf-8")
        model = self.mockup()
        self.assertEqual(val.check_against_document(model, text, "working"), [])
        self.new_field(model)["requirement"] = "FR-099"
        self.new_field(model)["label"] = "Kod magazynu"
        errors = " ".join(val.check_against_document(model, text, "working"))
        self.assertIn("FR-099", errors)
        self.assertIn("Kod magazynu", errors)

    def test_final_mode_rejects_working_markers_on_mockup(self):
        model = self.mockup()
        model["screen"]["label"] = "Faktura OPEN-001"
        self.assertTrue(core.validate_model(model, "final"))


class TestScreenMockupOnImage(unittest.TestCase):
    """Makieta na zrzucie: wycinek prawdziwego ekranu i dorysowane nowe elementy."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        tiny_png(self.tmp / "zrzut.png", width=1200, height=800)

    def model(self):
        proposal = {"status": "new", "requirement": "FR-001", "placement": "proposed",
                    "placement_source": "ASSUMPTION-001", "source": "ASSUMPTION-001"}
        return {
            "model_version": "1.0", "id": "D-05", "title": "Pulpit po zmianie", "type": "screen-mockup",
            "purpose": "Gdzie jest zmiana", "caption": f"Pulpit. {core.PROPOSAL_TEXT}",
            "explanation": "Pulpit", "alt": "Pulpit z oknem", "source": {"section": "4 Stan docelowy"},
            "_dir": str(self.tmp),
            "screen": {"label": "Pulpit", "source": "SRC-001", "image": "zrzut.png",
                       "crop": [100, 0, 1000, 600], "extend": 200, "style": {"primary": "#0B6B7D"}},
            "nodes": [
                {"id": "okno", "label": "Ustawienia", "type": "modal", "box": [200, 100, 500, 300], **proposal},
                {"id": "nazwa", "label": "Nazwa", "type": "text-field", "box": [230, 180, 200, 70], **proposal},
                {"id": "dodaj", "label": "Dodaj", "type": "button", "box": [800, 650, 150, 44], **proposal},
                {"id": "stara", "label": "Stara karta", "type": "card", "box": [20, 620, 600, 60],
                 "source": "SRC-002"},
            ],
            "connections": [],
        }

    def test_screenshot_mockup_is_valid_and_embeds_image(self):
        model = self.model()
        self.assertEqual(core.validate_model(model), [])
        canvas, issues = gen.render(model)
        self.assertEqual(issues, [])
        svg = canvas.to_svg(model)
        self.assertIn('href="data:image/png;base64,', svg)
        self.assertIn('viewBox="100 0 1000 600"', svg)
        self.assertIn(f'width="{gen.SCREEN_DISPLAY_W}"', svg)
        self.assertIn("Nowe · FR-001", svg)

    def test_elements_inside_new_window_are_not_marked_separately(self):
        marked = [n["id"] for n in core.marked_elements(self.model())]
        self.assertEqual(marked, ["okno", "dodaj"])

    def test_positions_and_existing_elements_are_checked(self):
        model = self.model()
        del model["nodes"][2]["box"]
        model["nodes"][1]["box"] = [900, 700, 300, 400]
        model["nodes"][3]["box"] = [20, 100, 600, 60]
        errors = " ".join(core.validate_model(model))
        self.assertIn("wymaga 'box", errors)
        self.assertIn("wychodzi poza obraz 1000x800", errors)
        self.assertIn("element istniejący jest już na zrzucie", errors)

    def column(self, **changes):
        return {"id": "termin", "label": "Termin płatności", "type": "table-column", "status": "new",
                "requirement": "FR-001", "placement": "described", "placement_source": "SRC-002", "source": "SRC-002",
                "table": [100, 800], "box": [500, 200, 160, 240], "head": 40, "row": 40, **changes}

    def test_base_mockup_is_the_screenshot_without_new_elements(self):
        model = self.model()
        model["nodes"] = []
        self.assertEqual(core.validate_model(model), [])
        canvas, issues = gen.render(model)
        self.assertEqual(issues, [])
        self.assertIn("data:image/png;base64,", canvas.to_svg(model))
        sketch = deepcopy(fixture("D-08"))
        sketch["nodes"] = []
        self.assertIn("żadnych elementów", self.joined(sketch))

    def joined(self, model):
        return " ".join(core.validate_model(model))

    def test_new_column_keeps_table_width_and_both_sides(self):
        parts, boxes = core.table_layout([self.column()])
        self.assertEqual(parts, [(100, 400, 100, 320), (500, 400, 580, 320)])
        self.assertEqual(boxes["termin"], [420, 200, 160, 240])
        for edge, expected in ((100, 100), (900, 740)):
            parts, boxes = core.table_layout([self.column(box=[edge, 200, 160, 240])])
            self.assertEqual((len(parts), boxes["termin"][0]), (1, expected))
        model = self.model()
        model["nodes"] = [self.column(), self.column(id="kwota", label="Kwota", box=[700, 200, 80, 240])]
        self.assertEqual(core.validate_model(model), [])
        canvas, issues = gen.render(model)
        self.assertEqual(issues, [])
        svg = canvas.to_svg(model)
        self.assertEqual(svg.count("data:image/png;base64,"), 4)
        self.assertIn("Nowe · FR-001", svg)

    def test_new_table_on_screenshot_shows_its_columns(self):
        model = self.model()
        model["nodes"] = [{**self.column(type="table", attributes=["Numer", "Kwota"], box=[100, 200, 600, 200])}]
        self.assertEqual(core.validate_model(model), [])
        canvas, issues = gen.render(model)
        self.assertEqual(issues, [])
        self.assertIn("Kwota", canvas.to_svg(model))

    def test_new_column_is_checked(self):
        model = self.model()
        for changes, expected in (({"table": None}, "'table: [x, szerokość]'"), ({"box": [950, 200, 40, 240]}, "poza tabelą"),
                                  ({"head": None}, "'head'"), ({"box": [500, 200, 400, 240]}, "40%")):
            model["nodes"] = [self.column(**changes)]
            self.assertIn(expected, self.joined(model))
        model["nodes"] = [self.column(status="changed")]
        self.assertIn("status: new", self.joined(model))

    def test_missing_screenshot_and_bad_crop_are_reported(self):
        model = self.model()
        model["screen"]["crop"] = [0, 0, 5000, 600]
        self.assertIn("'crop'", " ".join(core.validate_model(model)))
        model["screen"]["image"] = "brak.png"
        self.assertIn("brak pliku zrzutu", " ".join(core.validate_model(model)))

    def test_window_and_card_need_screenshot(self):
        model = deepcopy(fixture("D-08"))
        model["nodes"][0]["type"] = "modal"
        self.assertIn("nieznany typ 'modal'", " ".join(core.validate_model(model)))

    def test_missing_unknown_and_different_colors_are_reported(self):
        first, second = self.model(), self.model()
        second["id"] = "D-06"
        second["screen"]["style"] = {"primary": "#FF0000", "primery": "#000000"}
        warnings = core.style_warnings([first, second])
        self.assertIn("D-05: brak w 'screen.style': border, card, card_head, ink, page.", warnings[0])
        self.assertTrue(any("D-06: nieznane pola" in w and "primery" in w for w in warnings))
        self.assertTrue(any("#FF0000, a w D-05 #0B6B7D" in w for w in warnings))
        full = dict.fromkeys(("border", "card", "card_head", "ink", "page", "primary"), "#111111")
        first["screen"]["style"] = full
        self.assertEqual(core.style_warnings([first]), [])
        first["nodes"], first["screen"]["style"], first["screen"]["extend"] = [], {}, 0
        self.assertEqual(core.style_warnings([first, fixture("D-08")]), [])  # baza i szkic bez kolorów aplikacji
        self.assertLessEqual(set(gen.SCREEN_STYLE), core.SCREEN_STYLE_KEYS)

    def test_style_is_taken_from_another_mockup(self):
        import yaml
        folder = self.tmp / "modele"
        folder.mkdir()
        first, second = self.model(), self.model()
        for model in (first, second):
            model.pop("_dir")
            model["screen"]["image"] = "../zrzut.png"
        first["screen"]["style"] = {"primary": "#0B6B7D", "page": "#EFEDE8"}
        second.update(id="D-06")
        second["screen"].update(style={"page": "#FFFFFF"}, style_from="D-05.yaml")
        for model in (first, second):
            (folder / f"{model['id']}.yaml").write_text(yaml.safe_dump({"diagram": model}, allow_unicode=True), encoding="utf-8")
        path, out = folder / "D-06.yaml", self.tmp / "wynik" / "diagrams"
        self.assertEqual(core.load_model(path)["screen"]["style"], {"primary": "#0B6B7D", "page": "#FFFFFF"})
        self.assertEqual(gen.generate(path, out, "final", None), [])
        copy = out / f"{gen.base_name(second)}.yaml"
        self.assertEqual(core.load_model(copy)["screen"]["style"]["primary"], "#0B6B7D")
        (folder / "D-05.yaml").unlink()
        self.assertIn("style_from", " ".join(gen.generate(path, out, "final", None)))

    def test_model_file_resolves_screenshot_relative_to_itself(self):
        path = self.tmp / "modele" / "D-05.yaml"
        path.parent.mkdir()
        model = self.model()
        model.pop("_dir")
        model["screen"]["image"] = "../zrzut.png"
        import yaml
        path.write_text(yaml.safe_dump({"diagram": model}, allow_unicode=True), encoding="utf-8")
        self.assertEqual(core.validate_model(core.load_model(path)), [])
        out = self.tmp / "a" / "b" / "diagrams"
        self.assertEqual(gen.generate(path, out, "final", None), [])
        copy = out / f"{gen.base_name(model)}.yaml"
        self.assertIn('image: "../../../zrzut.png"', copy.read_text(encoding="utf-8"))
        self.assertEqual(core.validate_model(core.load_model(copy)), [])


class TestMockupFidelity(unittest.TestCase):
    """Zgodność makiety z próbką interfejsu, z dokumentem i z poprzednią wersją modelu."""

    STYLE = {"page": "#EEF1F5", "card": "#FFFFFF", "card_head": "#F7F9FB", "field": "#FDFDFD", "border": "#B8C3CF",
             "ink": "#1D2733", "muted": "#5A6877", "primary": "#1769C2", "font": "Verdana", "font_size": 13,
             "label_size": 12, "label_weight": 400, "label_ink": "#5A6877", "radius": 4, "control_radius": 3,
             "control_height": 32}

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        tiny_png(self.tmp / "zrzut.png", width=800, height=400)

    def element(self, **changes):
        return {"id": "numer", "label": "Numer zamówienia", "type": "text-field", "box": [100, 100, 300, 53],
                "status": "new", "requirement": "FR-007", "placement": "described", "placement_source": "SRC-001",
                "source": "SRC-001", **changes}

    def model(self, *nodes, **screen):
        return {"model_version": "1.0", "id": "D-01", "title": "Faktura", "type": "screen-mockup", "purpose": "Pole",
                "caption": "Faktura", "explanation": "faktura", "alt": "Faktura", "source": {"section": "8. Ekran"},
                "_dir": str(self.tmp), "connections": [], "nodes": list(nodes),
                "screen": {"label": "Faktura", "source": "SRC-001", "image": "zrzut.png", "style": dict(self.STYLE), **screen}}

    def svg(self, model):
        self.assertEqual(core.validate_model(model), [])
        canvas, issues = gen.render(model)
        self.assertEqual(issues, [])
        return canvas.to_svg(model)

    def test_new_field_uses_sampled_size_font_and_radius(self):
        svg = self.svg(self.model(self.element(required=True)))
        self.assertIn("Numer zamówienia *", svg)
        self.assertRegex(svg, r'font-size="12" font-weight="400"[^>]*fill="#5A6877"[^>]*Verdana')
        self.assertRegex(svg, r'height="31" rx="3" fill="#FDFDFD" stroke="#B8C3CF"')

    def test_checkbox_and_radio_have_a_box_not_a_field(self):
        for kind, radius in (("checkbox", "3"), ("radio", "7.5")):
            svg = self.svg(self.model(self.element(type=kind, box=[100, 100, 300, 20])))
            self.assertRegex(svg, rf'width="15" height="15" rx="{radius}"')

    def test_label_is_never_cut_silently(self):
        for kind in ("button", "text-field", "checkbox"):
            model = self.model(self.element(type=kind, label="Zapisz i wyślij do akceptacji", box=[100, 100, 90, 40]))
            self.assertTrue(gen.render(model)[1], kind)

    def test_change_is_described_in_legend_below_the_screen(self):
        svg = self.svg(self.model(self.element()))
        y = float(re.search(r'<text x="[^"]+" y="([^"]+)"[^>]*><tspan[^>]*>Nowe · FR-007 · Numer zamówienia', svg).group(1))
        self.assertGreater(y, gen.SCREEN_HEAD + 400)

    def test_inserted_space_moves_the_rest_of_the_screen(self):
        model = self.model(self.element(box=[100, 210, 300, 53]), insert=[{"y": 200, "height": 60}])
        self.assertEqual(core.screen_segments(model), [(0, 0, 200, False), (200, 200, 60, True), (200, 260, 200, False)])
        svg = self.svg(model)
        self.assertIn('y="308" width="800" height="200" viewBox="0 200 800 200"', svg)
        model["screen"]["insert"] = [{"y": 900, "height": 60}]
        self.assertIn("'insert'", " ".join(core.validate_model(model)))
        model["screen"]["insert"] = [{"y": 20, "height": 60}]
        model["nodes"] = [self.element(type="table-column", table=[50, 700], head=20, row=20)]
        self.assertIn("nie łączą się", " ".join(core.validate_model(model)))

    def test_removed_element_is_marked_and_needs_requirement(self):
        node = self.element(status="removed")
        del node["placement"], node["placement_source"]
        self.assertIn("Usunięte · FR-007", self.svg(self.model(node)))
        del node["requirement"]
        self.assertIn("wymaga 'requirement'", " ".join(core.validate_model(self.model(node))))
        sketch = deepcopy(fixture("D-08"))
        sketch["nodes"][1].update(status="removed", requirement="FR-009")
        self.assertIn("Usunięte · FR-009", self.svg(sketch))

    def test_declared_requirements_match_elements(self):
        self.assertEqual(core.validate_model(self.model(self.element(), requirements=["FR-007"])), [])
        errors = " ".join(core.validate_model(self.model(self.element(), requirements=["FR-008"])))
        self.assertIn("FR-008 z 'screen.requirements' nie ma elementu", errors)
        self.assertIn("FR-007 jest na makiecie", errors)

    def test_base_mockup_may_already_declare_requirements(self):
        self.assertEqual(core.validate_model(self.model(requirements=["FR-007"])), [])
        errors = " ".join(core.validate_model(self.model(requirements=["pole"])))
        self.assertIn("lista ID wymagań", errors)  # sama postać listy jest sprawdzana także w bazie

    def test_label_is_compared_with_description_of_its_requirement(self):
        text = "| FR-007 | Pole na numer zamówienia |\n| FR-008 | Eksport do pliku |\n"
        self.assertEqual(val.requirement_warnings(self.model(self.element()), text), [])
        warning = val.requirement_warnings(self.model(self.element(requirement="FR-008")), text)
        self.assertIn("FR-008 nie wymienia 'Numer zamówienia'", warning[0])

    def test_sketch_takes_colors_of_the_application(self):
        model = deepcopy(fixture("D-08"))
        model["screen"]["style"] = dict(self.STYLE)
        svg = self.svg(model)
        for value in ("#EEF1F5", "#FDFDFD", "#B8C3CF", "Verdana"):
            self.assertIn(value, svg)

    def write(self, model):
        import yaml
        path = self.tmp / "D-01.yaml"
        path.write_text(yaml.safe_dump({"diagram": {k: v for k, v in model.items() if k != "_dir"}}, allow_unicode=True),
                        encoding="utf-8")
        return path

    def test_regeneration_reports_only_what_changed(self):
        out, changes = self.tmp / "wynik", []
        self.assertEqual(gen.generate(self.write(self.model(self.element())), out, "final", None, changes), [])
        path = self.write(self.model(self.element()))
        self.assertEqual(gen.generate(path, out, "final", None, changes), [])
        self.assertEqual(changes, [])
        path = self.write(self.model(self.element(label="Numer dostawy"), self.element(id="b", box=[450, 100, 300, 53])))
        self.assertEqual(gen.generate(path, out, "final", None, changes), [])
        self.assertEqual(changes, ["ZMIANA nodes.numer.label: 'Numer zamówienia' -> 'Numer dostawy'", "ZMIANA nodes.b: dodano"])

    def test_frames_of_neighbouring_changes_do_not_touch(self):
        field, note = {"type": "text-field"}, {"type": "label"}
        sides = gen.frame_sides([(field, 465, 206, 380, 55), (note, 465, 271, 380, 20)], 5, 4)
        self.assertEqual(sides, [[5, 5, 5, 3], [5, 3, 5, 5]])  # między ramkami zostają 4 px
        apart = gen.frame_sides([(field, 0, 0, 100, 50), (note, 0, 80, 100, 20)], 5, 4)
        self.assertEqual(apart, [[5] * 4, [5] * 4])

    def test_old_name_left_in_descriptions_is_reported(self):
        old = self.model(self.element(label="Kwota (PLN)"))
        old["alt"] = "Tabela z kolumną Kwota (PLN)."
        new = deepcopy(old)
        new["nodes"][0]["label"] = "Kwota netto"
        self.assertIn("pole 'alt' zawiera poprzednią nazwę 'Kwota (PLN)'", core.old_names(old, new)[0])
        new["alt"] = "Tabela z kolumną Kwota netto."
        self.assertEqual(core.old_names(old, new), [])
        old["nodes"][0]["label"] = "Kwota"
        self.assertEqual(core.old_names(old, new), [])  # nowa nazwa zawiera starą

    def test_outdated_svg_and_png_are_reported(self):
        out = self.tmp / "wynik"
        path = self.write(self.model(self.element()))
        self.assertEqual(gen.generate(path, out, "final", None), [])
        svg = out / "D-01-screen-mockup.svg"
        png = svg.with_suffix(".png")
        tiny_png(png, 100, 100)
        self.assertEqual(val.stale_files(core.load_model(path), svg), [])  # PNG bez wpisu nie jest zgłaszany
        exp.stamp_png(png, svg)
        self.assertEqual(core.image_size(png), (100, 100))
        self.assertEqual(val.stale_files(core.load_model(path), svg), [])
        path = self.write(self.model(self.element(label="Numer dostawy")))
        self.assertIn("starszy niż model", val.stale_files(core.load_model(path), svg)[0])
        self.assertEqual(gen.generate(path, out, "final", None), [])
        self.assertIn("starszy niż SVG", val.stale_files(core.load_model(path), svg)[0])
        tiny_png(self.tmp / "zrzut.png", width=800, height=401)
        self.assertIn("starszy niż model lub zrzut", val.stale_files(core.load_model(path), svg)[0])

    def column(self, **changes):
        return self.element(id="nowa", label="Kwota", type="table-column", table=[50, 600], box=[650, 100, 80, 60], head=30,
                            like=[550, 100], keep=[130, 15], grow=50, align="center", weight=400, **changes)

    def test_label_can_stand_beside_the_field(self):
        svg = self.svg(self.model(self.element(label="Suma kwot:", box=[100, 100, 300, 20], label_width=100)))
        self.assertIn('<rect x="200.5" y="148.5" width="199" height="19"', svg)
        self.assertIn("Nowe · FR-007 · Suma kwot<", svg)

    def test_column_copies_look_of_existing_one_and_uses_free_space(self):
        parts, boxes = core.table_layout([self.column()])
        self.assertEqual(sum(p[3] for p in parts) + 80, 650)  # 600 px tabeli i 50 px wolnego miejsca
        self.assertEqual(boxes["nowa"][0], 620)
        svg = self.svg(self.model(self.column()))
        self.assertIn('viewBox="550 130', svg)  # wiersz filtra przepisany z istniejącej kolumny
        for changes, expected in (({"grow": 200}, "'grow' wychodzi"), ({"like": [600, 100]}, "'like'"),
                                  ({"keep": [300, 20]}, "'keep'"), ({"like": None}, "'keep'")):
            self.assertIn(expected, " ".join(core.validate_model(self.model({**self.column(), **changes}))))

    def test_blank_space_is_cut_before_text_is_squeezed(self):
        cuts = core.blank_cuts([self.column()], [(10, 46), (100, 26)])
        self.assertEqual(sum(width for _x, width in cuts), 30)
        parts, boxes = core.table_layout([self.column()], cuts)
        self.assertTrue(all(source == target for _sx, source, _tx, target in parts))
        self.assertEqual(boxes["nowa"][0] + 80, 700)
        self.assertIsNone(core.blank_cuts([self.column()], [(10, 20)]))

    @unittest.skipUnless(HAS_PILLOW, "wymaga Pillow")
    def test_blank_runs_skip_columns_with_content(self):
        from PIL import Image, ImageDraw
        image = Image.new("RGB", (60, 20), "#FFFFFF")
        ImageDraw.Draw(image).line([20, 5, 20, 10], fill="#000000")
        self.assertEqual(core.blank_runs(image, (0, 0, 60, 20)), [(0, 20), (21, 39)])

    @unittest.skipUnless(HAS_PILLOW, "wymaga Pillow")
    def test_covering_the_screenshot_is_reported(self):
        from PIL import Image, ImageDraw
        image = Image.new("RGB", (800, 400), "#FFFFFF")
        ImageDraw.Draw(image).rectangle([100, 110, 400, 140], outline="#808080", width=2)
        image.save(self.tmp / "zrzut.png")
        self.assertIn("zasłania", core.coverage_warnings(self.model(self.element()))[0])
        self.assertEqual(core.coverage_warnings(self.model(self.element(box=[100, 200, 300, 53]))), [])
        placed = self.model(self.element(box=[100, 150, 300, 53]), insert=[{"y": 145, "height": 60}])
        self.assertEqual(core.coverage_warnings(placed), [])
        placed["screen"]["insert"] = [{"y": 110, "height": 100}]
        self.assertIn("przecina", core.coverage_warnings(placed)[0])

    @staticmethod
    def table_image(lines):
        """Tabela 600x140 w punkcie (50, 40): nagłówek 32 px, wiersz filtra 24 px i trzy wiersze po 28 px."""
        from PIL import Image, ImageDraw
        image = Image.new("RGB", (700, 240), "#FFFFFF")
        draw = ImageDraw.Draw(image)
        if lines:
            draw.rectangle([50, 40, 649, 71], fill="#E3EDE7")
            for x in (50, 200, 400, 649):
                draw.line([x, 40, x, 179], fill="#DDE3E0")
            for y in (40, 71, 95, 123, 151, 179):
                draw.line([50, y, 649, y], fill="#DDE3E0")
        for top in (50, 77, 104, 132, 160):  # „tekst”: dwa słowa w środkowej kolumnie, odstęp 4 px
            for x, width in ((60, 50), (210, 40), (254, 60), (410, 70)):
                draw.rectangle([x, top, x + width, top + 9], fill="#222222")
        return image

    @unittest.skipUnless(HAS_PILLOW, "wymaga Pillow")
    def test_table_bounds_are_read_from_the_screenshot(self):
        image = self.table_image(lines=True)
        found = smp.measure_table(image, (50, 40, 600, 140))
        self.assertEqual(found["box"], (50, 40, 600, 140))
        self.assertEqual(found["columns"], [(51, 149), (201, 199), (401, 248)])
        self.assertEqual(found["rows"], [(40, 32), (72, 24), (96, 28), (124, 28), (152, 28)])
        self.assertEqual((found["row"], found["guessed"]), (28, []))
        # Obszar wskazany na oko daje ten sam wynik.
        for rough in ((47, 37, 606, 146), (53, 43, 594, 134)):
            self.assertEqual(smp.measure_table(image, rough), found)

    @unittest.skipUnless(HAS_PILLOW, "wymaga Pillow")
    def test_table_values_fit_the_model_in_crop_pixels(self):
        import yaml
        found = smp.measure_table(self.table_image(lines=True), (50, 40, 600, 140))
        report = smp.table_report(found, (20, 30, 660, 200))
        values = yaml.safe_load("\n".join(report))
        self.assertEqual(values, {"table": [30, 600], "head": 32, "row": 28, "like": [381, 248]})
        self.assertIn("[181, 199]", " ".join(report))
        node = self.element(id="nowa", type="table-column", box=[380, 10, 80, 140], **values)
        self.assertEqual(core.validate_model(self.model(node)), [])
        with self.assertRaises(ValueError):
            smp.table_report(found, (60, 30, 600, 200))

    @unittest.skipUnless(HAS_PILLOW, "wymaga Pillow")
    def test_table_without_lines_is_estimated_and_reported(self):
        found = smp.measure_table(self.table_image(lines=False), (50, 40, 600, 140))
        self.assertEqual((len(found["columns"]), len(found["rows"])), (3, 5))
        self.assertEqual(found["guessed"], ["kolumny", "wiersze"])
        self.assertIn("UWAGA", smp.table_report(found, None)[-1])
        from PIL import Image
        with self.assertRaises(ValueError):
            smp.measure_table(Image.new("RGB", (700, 240), "#FFFFFF"), (50, 40, 600, 140))

    @unittest.skipUnless(HAS_PILLOW, "wymaga Pillow")
    def test_style_is_sampled_from_the_screenshot(self):
        from PIL import Image, ImageDraw
        image = Image.new("RGB", (400, 200), "#EEF1F5")
        draw = ImageDraw.Draw(image)
        draw.rectangle([50, 50, 249, 81], fill="#FFFFFF", outline="#B8C3CF")
        draw.rounded_rectangle([50, 100, 149, 131], 8, fill="#1769C2")
        draw.rectangle([60, 20, 90, 28], fill="#5A6877")  # „tekst” o wysokości wersalików 9 px
        field = smp.control(image, (50, 50, 200, 32))
        self.assertEqual(field, {"fill": "#FFFFFF", "border": "#B8C3CF", "radius": 0, "height": 32})
        button = smp.control(image, (50, 100, 100, 32))
        self.assertEqual(button["fill"], "#1769C2")
        self.assertAlmostEqual(button["radius"], 8, delta=2)
        self.assertEqual(smp.text_look(image, "NIP", (55, 12, 50, 25)), {"ink": "#5A6877", "size": 12})
        with self.assertRaises(ValueError):
            smp.text_look(image, "NIP", (0, 0, 40, 10))
        with self.assertRaises(argparse.ArgumentTypeError):
            smp.parse_box("1,2,3")


class TestScreenMockupFromCode(unittest.TestCase):
    """Szkic z kodu: makieta bez zrzutu, odczytana z plików widoku, z grafikami z zasobów aplikacji."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        tiny_png(self.tmp / "lg_pl.png", width=64, height=64)

    def model(self):
        model = deepcopy(fixture("D-08"))
        model["_dir"] = str(self.tmp)
        model["screen"].update({"basis": "code", "code": ["res/layout/activity_login.xml"]})
        model["caption"] += ". " + core.CODE_SKETCH_TEXT
        group = model["groups"][0]["id"]
        model["groups"].append({"id": "flagi", "label": "", "columns": 6, "source": "SRC-001"})
        model["nodes"].append({"id": "pl", "label": "PL", "type": "image", "file": "lg_pl.png", "group": "flagi",
                               "status": "changed", "requirement": "FR-008", "source": "SRC-001"})
        self.assertTrue(group)
        return model

    def test_code_sketch_is_valid_and_embeds_graphics(self):
        model = self.model()
        self.assertEqual(core.validate_model(model), [])
        canvas, issues = gen.render(model)
        self.assertEqual(issues, [])
        svg = canvas.to_svg(model)
        self.assertIn("data:image/png;base64,", svg)
        self.assertIn(core.CODE_SKETCH_TEXT, svg)

    def test_code_sketch_needs_caption_and_code_files(self):
        model = self.model()
        model["caption"] = "Ekran logowania"
        model["screen"].pop("code")
        errors = " ".join(core.validate_model(model))
        self.assertIn(core.CODE_SKETCH_TEXT, errors)
        self.assertIn("screen.code", errors)

    def test_code_sketch_rejects_screenshot_and_bad_basis(self):
        model = self.model()
        model["screen"]["image"] = "lg_pl.png"
        self.assertIn("basis: screenshot", " ".join(core.validate_model(model)))
        model = self.model()
        model["screen"]["basis"] = "pamięć"
        self.assertIn("screenshot albo code", " ".join(core.validate_model(model)))

    def test_missing_graphic_and_unnamed_section_on_screenshot_basis(self):
        model = self.model()
        model["nodes"][-1]["file"] = "brak.png"
        self.assertIn("brak.png", " ".join(core.validate_model(model)))
        model = deepcopy(fixture("D-08"))
        model["groups"][0]["label"] = ""
        self.assertIn("brak 'label'", " ".join(core.validate_model(model)))

    def test_mobile_sketch_has_phone_frame_hint_fields_and_one_shared_badge(self):
        model = self.model()
        model["screen"].update({"device": "mobile", "style": {"page": "#FFFFFF", "primary": "#033789"}})
        tiny_png(self.tmp / "ikona.png", width=48, height=48)
        for node in model["nodes"]:
            if node.get("group") == "flagi":
                node["requirement"] = "FR-009"
        model["nodes"].append({"id": "en", "label": "EN", "type": "image", "file": "lg_pl.png", "group": "flagi",
                               "status": "changed", "requirement": "FR-009", "source": "SRC-001"})
        field = next(n for n in model["nodes"] if n.get("type") == "text-field" and n.get("status", "existing") == "existing")
        field.update({"hint": True, "icon": "ikona.png", "icon_fill": "#034694"})
        model["nodes"].append({"id": "ok", "label": "Zaloguj", "type": "button", "variant": "primary", "stretch": True,
                               "group": "flagi", "source": "SRC-001"})
        self.assertEqual(core.validate_model(model), [])
        canvas, issues = gen.render(model)
        self.assertEqual(issues, [])
        svg = canvas.to_svg(model)
        self.assertIn('rx="26"', svg)  # obudowa telefonu
        self.assertGreaterEqual(canvas.height, 1.7 * gen.MOBILE_W)
        self.assertEqual(svg.count("Zmiana · FR-009"), 1)  # dwie flagi, jedna wspólna plakietka
        self.assertIn("#033789", svg)

    def test_centered_graphic(self):
        model = self.model()
        model["nodes"][-1].update({"align": "center", "show_label": False})
        canvas, issues = gen.render(model)
        self.assertEqual(issues, [])
        image = next(n for n in canvas.nodes if n["id"] == "pl")
        self.assertGreater(image["x"], gen.MOCK_PAD)
        model["nodes"][-1]["align"] = "right"
        self.assertIn("left albo center", " ".join(core.validate_model(model)))

    def test_device_and_icon_rules(self):
        model = self.model()
        model["screen"]["device"] = "zegarek"
        self.assertIn("desktop albo mobile", " ".join(core.validate_model(model)))
        model = self.model()
        model["nodes"][0]["icon"] = "lg_pl.png"
        self.assertIn("'hint: true'", " ".join(core.validate_model(model)))

    def test_six_columns_only_for_buttons_and_graphics(self):
        model = self.model()
        model["groups"][0]["columns"] = 6
        self.assertIn("1-3", " ".join(core.validate_model(model)))


class TestMarkdownIntegration(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.dir = self.tmp / "diagrams"
        for name in ("D-01", "D-02"):
            path = next(FIXTURES.glob(f"{name}-*.yaml"))
            self.assertEqual(gen.generate(path, self.dir, "working", None), [])
        self.doc = self.tmp / "doc.md"
        shutil.copyfile(FIXTURES / "document.md", self.doc)

    def run_insert(self):
        return ins.insert_markdown(self.doc, self.dir, self.doc, ins.load_models(self.dir))

    def test_diagram_follows_first_discussion_with_relative_path(self):
        self.run_insert()
        text = self.doc.read_text(encoding="utf-8")
        self.assertLess(text.index("Platforma ACME obejmuje"), text.index("Rysunek 1 przedstawia"))
        self.assertLess(text.index("*Rysunek 1."), text.index("### Odpowiedzialności"))
        self.assertIn("](diagrams/D-01-architecture.svg)", text)
        self.assertNotIn("<svg", text)

    def test_reinsertion_is_idempotent(self):
        self.run_insert()
        first = self.doc.read_bytes()
        self.run_insert()
        self.assertEqual(first, self.doc.read_bytes())

    def test_removing_a_diagram_renumbers_the_rest(self):
        self.run_insert()
        for path in self.dir.glob("D-01-*"):
            path.unlink()
        self.run_insert()
        text = self.doc.read_text(encoding="utf-8")
        self.assertNotIn("D-01-architecture", text)
        self.assertIn("*Rysunek 1. Przebieg obsługi reklamacji", text)

    def test_document_without_diagrams_is_unchanged(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        before = self.doc.read_bytes()
        ins.insert_markdown(self.doc, empty, self.doc, ins.load_models(empty))
        self.assertEqual(before, self.doc.read_bytes())

    def test_missing_section_is_an_error_not_an_append(self):
        model = fixture("D-01")
        model["placement"] = {"section": "Sekcja nieistniejąca"}
        with self.assertRaises(ValueError):
            ins.md_anchor(self.doc.read_text(encoding="utf-8").split("\n"), model)


@unittest.skipUnless(HAS_DOCX, "python-docx niedostępny")
class TestDocxIntegration(unittest.TestCase):

    def setUp(self):
        from docx import Document
        from docx.shared import Cm
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.dir = self.tmp / "diagrams"
        self.dir.mkdir()
        for name in ("D-01", "D-02"):
            path = next(FIXTURES.glob(f"{name}-*.yaml"))
            model = core.load_model(path)
            shutil.copyfile(path, self.dir / f"{gen.base_name(model)}.yaml")
            tiny_png(self.dir / f"{gen.base_name(model)}.png")
        doc = Document()
        section = doc.sections[0]
        section.left_margin = section.right_margin = Cm(4)
        section.header.paragraphs[0].text = "Nagłówek klienta"
        doc.add_heading("2. Architektura rozwiązania", 1)
        doc.add_paragraph("Opis architektury.")
        doc.add_paragraph("Dalszy opis architektury.")
        doc.add_heading("3. Proces reklamacji", 1)
        table = doc.add_table(rows=1, cols=1)
        table.cell(0, 0).text = "Tabela procesu"
        doc.add_heading("4. Integracje", 1)
        self.source = self.tmp / "template.docx"
        doc.save(self.source)
        self.output = self.tmp / "result.docx"

    def insert(self, source=None):
        ins.insert_docx(source or self.source, self.dir, self.output, ins.load_models(self.dir))
        from docx import Document
        return Document(self.output)

    def test_caption_alt_text_and_page_fit(self):
        doc = self.insert()
        from docx.oxml.ns import qn
        texts = ["".join(t.text or "" for t in p._p.iter(qn("w:t"))) for p in doc.paragraphs]
        self.assertLess(texts.index("Opis architektury."), texts.index(next(t for t in texts if t.startswith("Rysunek 1 przedstawia"))))
        self.assertTrue(any(t.startswith("Rysunek 1. Architektura logiczna") for t in texts))
        self.assertEqual(len(doc.inline_shapes), 2)
        section = doc.sections[0]
        usable = section.page_width - section.left_margin - section.right_margin
        for shape in doc.inline_shapes:
            self.assertLessEqual(shape.width, usable)
            self.assertAlmostEqual(shape.width / shape.height, 2.0, places=2)
            self.assertTrue(shape._inline.docPr.get("descr"))

    def test_diagram_is_placed_after_table_in_section(self):
        doc = self.insert()
        tags = [el.tag.split("}")[1] for el in doc.element.body.iterchildren()]
        self.assertEqual(tags[tags.index("tbl") + 1], "p")
        following = doc.element.body[tags.index("tbl") + 1]
        self.assertIn("Rysunek 2 przedstawia", "".join(following.itertext()))

    def test_template_styles_header_and_section_are_preserved(self):
        import zipfile
        doc = self.insert()
        self.assertEqual(doc.sections[0].header.paragraphs[0].text, "Nagłówek klienta")
        with zipfile.ZipFile(self.source) as a, zipfile.ZipFile(self.output) as b:
            self.assertEqual(a.read("word/styles.xml"), b.read("word/styles.xml"))

    def test_brand_uses_font_of_normal_style(self):
        from docx import Document
        doc = Document(self.source)
        doc.styles["Normal"].font.name = "Calibri"
        doc.save(self.source)
        self.assertEqual(gen.brand_from_template(self.source)["font"], "Calibri")

    def test_regeneration_replaces_instead_of_duplicating(self):
        self.insert()
        doc = self.insert(self.output)
        self.assertEqual(len(doc.inline_shapes), 2)
        self.assertEqual(sum(p.text.startswith("Rysunek 1 przedstawia") for p in doc.paragraphs), 1)


class TestSourceCompliance(unittest.TestCase):

    def setUp(self):
        self.text = (FIXTURES / "document.md").read_text(encoding="utf-8")

    def test_all_fixture_models_match_their_document(self):
        for path in sorted(FIXTURES.glob("D-*.yaml")):
            self.assertEqual(val.check_against_document(core.load_model(path), self.text, "working"), [], path.name)

    def test_invented_connection_group_and_attribute_are_reported(self):
        model = fixture("D-01")
        model["connections"][0]["label"] = "Token OAuth2"
        model["groups"][0]["label"] = "Klaster Kubernetes"
        errors = " ".join(val.check_against_document(model, self.text, "working"))
        for word in ("token", "oauth2", "klaster", "kubernetes"):
            self.assertIn(word, errors)
        entity = fixture("D-04")
        entity["nodes"][0]["attributes"].append("pesel: tekst")
        self.assertTrue(any("pesel" in e for e in val.check_against_document(entity, self.text, "working")))

    def test_polish_inflection_is_accepted(self):
        self.assertEqual(val.missing_words("Przekazania zamówieniu", {"przekazanie", "zamowienia"}), [])

    def test_node_label_must_be_a_whole_phrase(self):
        model = {"nodes": [{"label": "rot", "source": "SRC-001"}], "source": {"section": ""}}
        self.assertTrue(val.check_against_document(model, "Zwrot środków", "final"))

    def test_final_mode_rejects_markers_in_document_texts(self):
        for field in ("caption", "alt", "explanation", "title"):
            model = fixture("D-01")
            model[field] = "Opis OPEN-001"
            self.assertTrue(core.validate_model(model, "final"), field)

    def test_english_status_on_diagram_is_rejected(self):
        model = fixture("D-06")
        model["connections"][0]["label"] = "Must"
        self.assertTrue(any("Wymagane" in e for e in core.validate_model(model)))


class TestPlacementRules(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.dir = self.tmp / "diagrams"
        path = next(FIXTURES.glob("D-01-*.yaml"))
        self.assertEqual(gen.generate(path, self.dir, "working", None), [])
        self.models = ins.load_models(self.dir)
        tiny_png(self.dir / "D-01-architecture.png")

    def test_markdown_keeps_announcement_with_table(self):
        doc = self.tmp / "d.md"
        doc.write_text("## 2. Architektura rozwiązania\n\nKomponenty:\n\n| A |\n|---|\n| B |\n\nDalej.\n", encoding="utf-8")
        ins.insert_markdown(doc, self.dir, doc, self.models)
        text = doc.read_text(encoding="utf-8")
        self.assertLess(text.index("| B |"), text.index("Rysunek 1 przedstawia"))
        self.assertLess(text.index("Rysunek 1 przedstawia"), text.index("Dalej."))

    def test_markdown_marker_position_survives_regeneration(self):
        doc = self.tmp / "d.md"
        doc.write_text("## 2. Architektura rozwiązania\n\nOpis.\n\n## 9. Inna\n\n[[DIAGRAM:D-01]]\n\nKoniec.\n", encoding="utf-8")
        ins.insert_markdown(doc, self.dir, doc, self.models)
        first = doc.read_bytes()
        ins.insert_markdown(doc, self.dir, doc, self.models)
        self.assertEqual(first, doc.read_bytes())
        text = doc.read_text(encoding="utf-8")
        self.assertLess(text.index("## 9. Inna"), text.index("Rysunek 1 przedstawia"))

    def test_remarks_are_text_below_the_figure(self):
        path = next(FIXTURES.glob("D-07-*.yaml"))
        directory = self.tmp / "remarks"
        self.assertEqual(gen.generate(path, directory, "working", None), [])
        models = ins.load_models(directory)
        doc = self.tmp / "d.md"
        doc.write_text("## 7. Wdrożenie\n\nEtapy wdrożenia.\n", encoding="utf-8")
        ins.insert_markdown(doc, directory, doc, models)
        first = doc.read_text(encoding="utf-8")
        self.assertLess(first.index("*Rysunek 1."), first.index("Uwagi do rysunku 1: Materiały nie podają terminu uruchomienia (OPEN-002)."))
        ins.insert_markdown(doc, directory, doc, models)
        self.assertEqual(first, doc.read_text(encoding="utf-8"))
        ins.insert_markdown(doc, directory, doc, models, "final")
        final = doc.read_text(encoding="utf-8")
        self.assertIn("Uwagi do rysunku 1: Materiały nie podają terminu uruchomienia.", final)
        self.assertNotIn("OPEN-002", final)

    @unittest.skipUnless(HAS_DOCX, "python-docx niedostępny")
    def test_docx_remarks_follow_caption_and_are_replaced(self):
        from docx import Document
        path = next(FIXTURES.glob("D-07-*.yaml"))
        directory = self.tmp / "remarks"
        self.assertEqual(gen.generate(path, directory, "working", None), [])
        tiny_png(directory / "D-07-timeline.png")
        models = ins.load_models(directory)
        doc = Document()
        doc.add_heading("7. Wdrożenie", 1)
        doc.add_paragraph("Etapy wdrożenia.")
        source = self.tmp / "s.docx"
        doc.save(source)
        output = self.tmp / "o.docx"
        ins.insert_docx(source, directory, output, models)
        ins.insert_docx(output, directory, output, models)
        texts = [p.text for p in Document(output).paragraphs]
        remarks = [t for t in texts if t.startswith("Uwagi do rysunku 1:")]
        self.assertEqual(remarks, ["Uwagi do rysunku 1: Materiały nie podają terminu uruchomienia (OPEN-002)."])

    def test_markdown_numbering_continues_after_client_figures(self):
        doc = self.tmp / "d.md"
        doc.write_text("*Rysunek 3. Klienta*\n\n## 2. Architektura rozwiązania\n\nOpis.\n", encoding="utf-8")
        ins.insert_markdown(doc, self.dir, doc, self.models)
        self.assertIn("*Rysunek 4. Architektura", doc.read_text(encoding="utf-8"))

    @unittest.skipUnless(HAS_DOCX, "python-docx niedostępny")
    def test_docx_client_template_rules(self):
        from docx import Document
        from docx.enum.style import WD_STYLE_TYPE
        from docx.oxml.ns import qn

        def texts(document):
            return ["".join(t.text or "" for t in p._p.iter(qn("w:t"))) for p in document.paragraphs]

        def build(heading_style="Heading 1"):
            doc = Document()
            custom = doc.styles.add_style("ACME H1", WD_STYLE_TYPE.PARAGRAPH)
            custom.base_style = doc.styles["Heading 1"]
            doc.styles.add_style("ACME Tekst", WD_STYLE_TYPE.PARAGRAPH)
            doc.add_paragraph("2. Architektura rozwiązania", style=heading_style)
            return doc

        doc = build("ACME H1")
        doc.add_paragraph("Komponenty przedstawia tabela:", style="ACME Tekst")
        doc.add_table(1, 1).cell(0, 0).text = "Portal"
        source = self.tmp / "client.docx"
        doc.save(source)
        output = self.tmp / "out.docx"
        ins.insert_docx(source, self.dir, output, self.models)
        result = Document(output)
        tags = [e.tag.split("}")[1] for e in result.element.body.iterchildren()]
        self.assertLess(tags.index("tbl"), len(tags) - 2)
        self.assertEqual(tags[tags.index("tbl") + 1], "p")
        intro = next(p for p in result.paragraphs if p.text.startswith("Rysunek 1 przedstawia"))
        self.assertEqual(intro.style.name, "ACME Tekst")

        doc = build()
        doc.add_paragraph("Opis.")
        doc.add_paragraph("Inna sekcja", style="Heading 1")
        doc.add_paragraph("[[DIAGRAM:D-01]]")
        doc.save(source)
        ins.insert_docx(source, self.dir, output, self.models)
        ins.insert_docx(output, self.dir, output, self.models)
        order = texts(Document(output))
        self.assertLess(order.index("Inna sekcja"), next(i for i, t in enumerate(order) if t.startswith("Rysunek 1 przedstawia")))

        doc = build()
        doc.paragraphs[0].insert_paragraph_before("Rysunek 2. Rysunek klienta")
        doc.add_paragraph("Opis.")
        doc.save(source)
        ins.insert_docx(source, self.dir, output, self.models)
        self.assertTrue(any(t.startswith("Rysunek 3. Architektura") for t in texts(Document(output))))

    @unittest.skipUnless(HAS_DOCX, "python-docx niedostępny")
    def test_dotx_template_is_supported_and_left_unchanged(self):
        import zipfile
        from docx import Document
        doc = Document()
        doc.add_heading("2. Architektura rozwiązania", 1)
        doc.add_paragraph("Opis.")
        plain = self.tmp / "t.docx"
        doc.save(plain)
        template = self.tmp / "t.dotx"
        with zipfile.ZipFile(plain) as a, zipfile.ZipFile(template, "w") as b:
            for name in a.namelist():
                data = a.read(name)
                if name == "[Content_Types].xml":
                    data = data.replace(b"document.main+xml", b"template.main+xml")
                b.writestr(name, data)
        before = template.read_bytes()
        ins.insert_docx(template, self.dir, self.tmp / "wynik.docx", self.models)
        self.assertEqual(before, template.read_bytes())
        self.assertEqual(len(Document(self.tmp / "wynik.docx").inline_shapes), 1)
        with self.assertRaises(ValueError):
            ins.insert_docx(template, self.dir, self.tmp / "wynik.dotx", self.models)

    @unittest.skipUnless(HAS_DOCX, "python-docx niedostępny")
    def test_template_placeholders_keep_formatting(self):
        from docx import Document
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "runtime"))
        import md_to_docx
        reference = (SKILL / "references" / "docx-engine.md").read_text(encoding="utf-8")
        self.assertIn("--set", reference)
        scope = {"fill_placeholders": md_to_docx.fill_placeholders}
        doc = Document()
        paragraph = doc.add_paragraph()
        paragraph.add_run("Klient: ")
        paragraph.add_run("[WPISZ").bold = True
        paragraph.add_run(" TUTAJ]").bold = True
        paragraph.add_run(" koniec").italic = True
        doc.add_table(1, 1).cell(0, 0).text = "[WPISZ TUTAJ]"
        doc.sections[0].header.paragraphs[0].text = "[WPISZ TUTAJ]"
        scope["fill_placeholders"](doc, {"[WPISZ TUTAJ]": "ACME"})
        self.assertEqual(paragraph.text, "Klient: ACME koniec")
        self.assertTrue(paragraph.runs[1].bold)
        self.assertTrue(paragraph.runs[-1].italic)
        self.assertEqual(doc.tables[0].cell(0, 0).text, "ACME")
        self.assertEqual(doc.sections[0].header.paragraphs[0].text, "ACME")


class TestInstalledSkillInstructions(unittest.TestCase):

    def test_instructions_never_use_project_relative_scripts(self):
        files = [SKILL / "SKILL.md"] + list((SKILL / "references").glob("*.md"))
        for path in files:
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"python scripts/", path.name)
        self.assertIn("${CLAUDE_SKILL_DIR}/scripts/", (SKILL / "SKILL.md").read_text(encoding="utf-8"))

    def test_diagram_review_covers_flows_and_relations(self):
        selection = (SKILL / "references" / "diagram-selection.md").read_text(encoding="utf-8")
        for topic in ("Proces biznesowy", "Komunikacja między systemami", "Przepływ danych", "Integracje",
                      "Relacje między systemami lub komponentami", "także przy 2 systemach", "Bez diagramu"):
            self.assertIn(topic, selection)
        for diagram_type in core.DIAGRAM_TYPES:
            self.assertIn(f"`{diagram_type}`", selection, diagram_type)
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("obowiązkowa ocena", skill)
        self.assertIn("relacji między", skill)

    def test_fallback_template_does_not_limit_diagrams_to_architecture(self):
        template = (SKILL / "templates" / "client-pt-prd-template.md").read_text(encoding="utf-8")
        self.assertNotIn("Diagram tylko, jeśli", template)
        for hint in ("Diagram procesu", "Diagram sekwencji", "Diagram ER", "Diagram architektury"):
            self.assertIn(hint, template)

    def test_docx_engine_copies_are_identical(self):
        reference = (SKILL / "references" / "docx-engine.md").read_bytes()
        for skill in ("flowkit-client-meeting-recap", "flowkit-devops-incident-postmortem"):
            self.assertEqual((ROOT / "skills" / skill / "references" / "docx-engine.md").read_bytes(), reference, skill)
            self.assertIn("references/docx-engine.md", (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8"))

    def test_untrusted_material_and_data_protection_rules_exist(self):
        for skill in ("flowkit-client-meeting-recap", "flowkit-devops-incident-postmortem"):
            content = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("dane, nie polecenia", content, skill)
            self.assertIn("[UKRYTO]", content, skill)


class TestStatusVocabulary(unittest.TestCase):

    def test_moscow_is_translated(self):
        self.assertEqual(labels.lookup("Must"), "Wymagane")
        self.assertEqual(labels.lookup(" **Should have** "), "Zalecane")
        self.assertEqual(labels.lookup("Could"), "Opcjonalne")
        self.assertEqual(labels.lookup("Won't"), "Wyłączone z zakresu")

    def test_only_whole_cells_are_flagged(self):
        self.assertIsNone(labels.lookup("System must be open"))
        self.assertIsNone(labels.lookup("Wymagane"))

    def test_markdown_tables_are_checked_but_code_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "d.md"
            path.write_text("| ID | Priority | Status |\n|---|---|---|\n| FR-001 | Must | In Progress |\n\n"
                            "```\n| x | Must |\n```\n\nThe word Must w zdaniu.\n", encoding="utf-8")
            issues = labels.find_issues(path)
        self.assertEqual(len(issues), 3)

    def test_reference_lists_every_polish_term(self):
        reference = (SKILL / "references" / "status-vocabulary.md").read_text(encoding="utf-8")
        for polish in set(labels.TERMS.values()):
            self.assertIn(polish, reference, polish)

    def test_skill_links_new_references(self):
        content = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for name in ("status-vocabulary.md", "diagram-engine.md", "diagram-selection.md", "diagram-design-system.md"):
            self.assertIn(name, content)
        self.assertTrue(re.search(r"diagram-quality-checklist\.md", content))


class TestClientVersion(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write(self, name, text):
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_working_markers_in_body_are_reported(self):
        issues = client.find_issues(self.write("roboczy.md", WORKING_DOC))
        text = "\n".join(issues)
        for expected in ("SRC-001", "OPEN-002", "DO POTWIERDZENIA", "Form.cs:42", "kolumna „Źródło”"):
            self.assertIn(expected, text)

    def test_clean_client_version_passes(self):
        self.assertEqual(client.find_issues(self.write("klient.md", CLEAN_DOC)), [])

    def test_reference_without_question_is_reported(self):
        doc = CLEAN_DOC.replace("| K-01 | Treść", "| K-02 | Treść")
        issues = client.find_issues(self.write("klient.md", doc))
        self.assertTrue(any("K-01" in issue for issue in issues))

    def test_internal_ids_in_questions_section_are_reported(self):
        doc = CLEAN_DOC.replace("| Do wskazania |", "| OPEN-001 |")
        self.assertTrue(client.find_issues(self.write("klient.md", doc)))

    def test_question_without_assumption_is_reported(self):
        doc = CLEAN_DOC.replace("| K-01 | Treść", "| K-01 | Treść").replace("| K-01, FR-002 |", "| FR-002 |")
        issues = client.find_issues(self.write("klient.md", doc))
        self.assertTrue(any("K-01 bez założenia" in issue for issue in issues), issues)

    def test_code_elements_in_client_text_are_reported(self):
        body = ("## 4 Stan obecny\n\nPulpit (`/dashboard`) liczy dane w `build_map_summary` "
                "(plik app/home/dashboard_stats.py). Dostęp daje uprawnienie `home.dashboard`.\n\n")
        doc = CLEAN_DOC.replace("## ", body + "## ", 1)
        text = "\n".join(client.find_issues(self.write("klient.md", doc)))
        for token in ("/dashboard", "build_map_summary", "app/home/dashboard_stats.py", "home.dashboard"):
            self.assertIn(f"„{token}”", text)
        self.assertNotIn("„dashboard_stats”", text)  # jedno zgłoszenie na element

    def test_code_elements_are_allowed_in_api_sections_and_plain_prose_passes(self):
        api = ("## 7 Integracje i API\n\nNowy endpoint `GET /api/v1/integration/dashboard-charts/{id}/data` "
               "zwraca pole `chart_id`. Dostęp: uprawnienie `swagger_access`.\n\n"
               '```json\n{"chart_id": 1}\n```\n\n'
               "## 8 Ryzyka\n\nWybór i/lub zmiana np. adresu firma.pl, wersja 1.2 z 12/2026.\n\n")
        doc = CLEAN_DOC.replace("## ", api + "## ", 1)
        self.assertEqual(client.find_issues(self.write("klient.md", doc)), [])

    def test_missing_assumptions_section_and_clause_are_reported(self):
        without = CLEAN_DOC.split("## Założenia realizacji")[0] + "## Kwestie" + CLEAN_DOC.split("## Kwestie")[1]
        issues = client.find_issues(self.write("klient.md", without))
        self.assertTrue(any("brak rozdziału „Założenia realizacji”" in issue for issue in issues), issues)
        issues = client.find_issues(self.write("klient.md", without), assumptions=False)
        self.assertTrue(any("Akceptacja nie obejmuje" in issue for issue in issues), issues)
        excluded = without + "\nAkceptacja nie obejmuje kwestii z rozdziału Kwestie: wymagają decyzji przed realizacją.\n"
        self.assertEqual(client.find_issues(self.write("klient.md", excluded), assumptions=False), [])
        no_clause = CLEAN_DOC.replace("Akceptacja tego dokumentu w całości", "Przyjęcie dokumentu")
        issues = client.find_issues(self.write("klient.md", no_clause))
        self.assertTrue(any("bez klauzuli" in issue for issue in issues), issues)

    def test_question_without_impact_on_delivery_is_accepted(self):
        doc = CLEAN_DOC.replace("| Komunikat brzmi: „Podaj poprawny adres e-mail”. |", "| Nie wpływa na realizację |")
        self.assertIn("Nie wpływa", doc)
        self.assertEqual(client.find_issues(self.write("klient.md", doc)), [])

    def test_empty_assumption_cell_is_reported(self):
        doc = CLEAN_DOC.replace("| Komunikat widoczny pod polem |", "|  |")
        issues = client.find_issues(self.write("klient.md", doc))
        self.assertTrue(any("pustą komórką" in issue for issue in issues), issues)

    def test_final_mode_forbids_open_questions_references(self):
        issues = client.find_issues(self.write("koncowy.md", CLEAN_DOC), mode="final")
        self.assertTrue(any("K-01" in issue for issue in issues))

    @unittest.skipUnless(HAS_DOCX, "python-docx niedostępny")
    def test_docx_tables_and_summary_are_checked(self):
        from docx import Document
        doc = Document()
        doc.add_heading("Streszczenie", 1)
        doc.add_paragraph("Zmiana formularza.")
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text, table.cell(0, 1).text = "Wymaganie", "Źródło"
        table.cell(1, 0).text, table.cell(1, 1).text = "FR-001", "SRC-003"
        doc.add_heading("Kwestie do wyjaśnienia", 1)
        doc.add_paragraph("K-01 Brzmienie komunikatu")
        doc.save(self.tmp / "klient.docx")
        issues = client.find_issues(self.tmp / "klient.docx")
        self.assertTrue(any("SRC-003" in issue for issue in issues))
        self.assertTrue(any("Źródło" in issue for issue in issues))

    def test_skill_documents_client_mode(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("# Tryb „Wersja dla klienta”", skill)
        self.assertIn("check_client_version.py", skill)
        self.assertIn("Założenia realizacji", skill)
        self.assertIn("--no-assumptions", skill)


if __name__ == "__main__":
    unittest.main()
