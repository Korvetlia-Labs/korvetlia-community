# SPDX-License-Identifier: MIT
"""Korvetlia Community — aplicação Kivy (desktop). Ponto de entrada.

Uso:  python -m app.main        (banco local; ver docs/USER_GUIDE.md)
      KORVETLIA_DB=/caminho/db.sqlite3 python -m app.main
"""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

from kivy.app import App
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.label import Label

from app.crm_screens import ActivitiesScreen, ContractsScreen
from app.finance_screens import StatementScreen
from app.project_screens import InventoryScreen, ProjectsScreen
from app.sales_screen import SalesScreen
from app.screens import (
    CalculatorScreen,
    DashboardScreen,
    LibraryScreen,
    SettingsScreen,
    build_finance_screen,
    build_party_screen,
    build_product_screen,
)
from app.theme import CURRENT_TEXT, PRIMARY, THEMES, resolve, set_current_theme
from core.i18n import normalize as normalize_locale
from core.i18n import t as tr
from core.repositories.database import Database
from core.services import (
    CatalogService,
    ContractService,
    CrmService,
    DashboardService,
    FinanceService,
    ImportExportService,
    LibraryService,
    ProjectService,
    SalesService,
)


def default_db_path() -> Path:
    env = os.environ.get("KORVETLIA_DB")
    if env:
        return Path(env)
    try:
        from kivy.utils import platform

        if platform == "android":
            try:
                from android.storage import app_storage_path

                return Path(app_storage_path()) / "korvetlia.db"
            except Exception:
                pass  # cai para o caminho padrão abaixo
    except Exception:
        pass
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "korvetlia-community" / "korvetlia.db"


_APP_ICON = Path(__file__).resolve().parents[1] / "assets" / "brand" / "optimized" / "icon-512.png"


class KorvetliaApp(App):
    title = "Korvetlia Community"
    icon = str(_APP_ICON) if _APP_ICON.exists() else ""

    def _init_services(self):
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        self.db_path = default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db = Database(self.db_path)
        self.default_export_dir = self.db_path.parent / "exports"
        finance = FinanceService(self.db)
        catalog = CatalogService(self.db)
        self.services = SimpleNamespace(
            crm=CrmService(self.db),
            catalog=catalog,
            finance=finance,
            sales=SalesService(self.db, catalog, finance=finance),
            dashboard=DashboardService(self.db, finance),
            library=LibraryService(self.db),
            import_export=ImportExportService(self.db),
            contracts=ContractService(self.db),
            projects=ProjectService(self.db),
        )
        self.theme_name = self.db.get_setting("theme", "light") or "light"
        self.locale_name = normalize_locale(self.db.get_setting("locale", "pt-BR"))

    def apply_locale(self, locale: str):
        # Produto inicial exclusivamente pt-BR: qualquer valor resolve para pt-BR.
        self.locale_name = normalize_locale(locale)
        self.db.set_setting("locale", self.locale_name)

    def apply_theme(self, name: str):
        self.theme_name = name
        self.db.set_setting("theme", name)
        resolved = resolve(name)
        if Window is not None:  # em execução headless (CI/mock) não existe janela
            Window.clearcolor = THEMES[resolved]["bg"]
        self.root = self.build()

    def on_start(self):
        self._init_services()

    def build(self):
        self._init_services()
        resolved = set_current_theme(self.theme_name)
        if Window is not None:  # em execução headless (CI/mock) não existe janela
            Window.clearcolor = THEMES[resolved]["bg"]
        root = BoxLayout(orientation="horizontal", spacing=0)
        sidebar = BoxLayout(orientation="vertical", spacing=4, padding=10, size_hint_x=0.22)
        # Marca: usa o logo otimizado se existir; caso contrário, assinatura textual
        # (nunca substitui os arquivos originais de marca).
        logo_path = Path(__file__).resolve().parents[1] / "assets" / "brand" / "optimized" / "logo-sem-tipografia.png"
        if logo_path.exists():
            sidebar.add_widget(Image(source=str(logo_path), size_hint_y=None, height=90))
        else:
            sidebar.add_widget(Label(text="K", font_size=54, bold=True, color=PRIMARY[:3] + (1,), size_hint_y=None, height=80))
        sidebar.add_widget(Label(text="Korvetlia\nCommunity", bold=True, color=CURRENT_TEXT[0], size_hint_y=None, height=56))
        content = BoxLayout(orientation="vertical")
        screens = {
            "dashboard": DashboardScreen(self),
            "crm": build_party_screen(self),
            "products": build_product_screen(self),
            "sales": SalesScreen(self),
            "finance": build_finance_screen(self),
            "activities": ActivitiesScreen(self),
            "contracts": ContractsScreen(self),
            "projects": ProjectsScreen(self),
            "inventory": InventoryScreen(self),
            "statement": StatementScreen(self),
            "calculators": CalculatorScreen(self),
            "templates": LibraryScreen(self, "templates", "Biblioteca de Templates"),
            "kits": LibraryScreen(self, "kits", "Biblioteca de Kits Operacionais"),
            "settings": SettingsScreen(self),
        }

        def show(screen_id):
            content.clear_widgets()
            content.add_widget(screens[screen_id])
            if screen_id == "dashboard":
                screens[screen_id].refresh()
            if screen_id == "sales":
                screens[screen_id]._reload_lists()
            if screen_id == "inventory":
                screens[screen_id]._reload()
            if screen_id == "statement":
                screens[screen_id]._reload()

        for screen_id in screens:
            b = Button(text=tr(f"nav.{screen_id}", self.locale_name), size_hint_y=None, height=42)
            b.background_normal = ""
            b.background_down = ""
            b.background_color = PRIMARY if screen_id == "dashboard" else (0.88, 0.90, 0.88, 1)
            b.color = (1, 1, 1, 1) if screen_id == "dashboard" else (0.08, 0.10, 0.09, 1)
            b.bind(on_press=lambda _btn, n=screen_id: show(n))
            sidebar.add_widget(b)
        sidebar.add_widget(Label(text=tr("app.tagline", self.locale_name), color=CURRENT_TEXT[0], size_hint_y=None, height=34))
        sidebar.add_widget(Label(size_hint_y=1))  # espaçador: grupo de navegação ancora no topo
        root.add_widget(sidebar)
        root.add_widget(content)
        show("dashboard")
        return root


def main():
    KorvetliaApp().run()


if __name__ == "__main__":
    main()
