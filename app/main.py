# SPDX-License-Identifier: MIT
"""Shell da aplicação Kivy: navegação responsiva, tema e telas.

- Barra lateral rolável (todos os destinos alcançáveis em qualquer altura).
- Abaixo de ~680dp de largura a barra lateral vira menu popup (☰).
- Janela nunca é menor que o mínimo utilizável; ao restaurar, o layout é
  recalculado (minimizar não deixa a tela "quebrada").
"""

from __future__ import annotations

import sys

# Modo de autoverificação: roda antes de importar o Kivy (sem janela/OpenGL).
if "--smoke" in sys.argv or "--check" in sys.argv:
    from app.smoke import run_smoke

    raise SystemExit(run_smoke())

from pathlib import Path  # noqa: E402

from kivy.app import App
from kivy.config import Config
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView

# Economiza CPU enquanto a janela está minimizada e evita renders com a janela
# em tamanho degenerado. Precisa ser definido antes da janela existir.
try:
    Config.set("kivy", "pause_on_minimize", "1")
except Exception:  # configuração já carregada/janela criada: sem efeito colateral  # nosec B110
    pass

from app.admin_screens import AdminScreen, ChangePasswordScreen, LoginScreen  # noqa: E402
from app.commercial_screens import CommercialScreen  # noqa: E402
from app.crm_screens import ActivitiesScreen, ContractsScreen  # noqa: E402
from app.enterprise_screens import SupportAutomationScreen  # noqa: E402
from app.export_screen import ExportScreen  # noqa: E402
from app.extra_screens import AccountsScreen, OpportunitiesScreen, PurchasesScreen  # noqa: E402
from app.finance_advanced_screen import FinanceAdvancedScreen  # noqa: E402
from app.finance_screens import StatementScreen  # noqa: E402
from app.project_screens import InventoryScreen, ProjectsScreen  # noqa: E402
from app.reports_screens import DocumentsScreen, ReportsScreen  # noqa: E402
from app.sales_screen import SalesScreen  # noqa: E402
from app.screens import (  # noqa: E402
    CalculatorScreen,
    DashboardScreen,
    LibraryScreen,
    SettingsScreen,
    build_finance_screen,
    build_party_screen,
    build_product_screen,
)
from app.supply_screens import PurchaseAdvancedScreen, WarehousesScreen  # noqa: E402
from app.theme import CURRENT, PRIMARY, set_current_theme  # noqa: E402
from app.ui import MEDIUM, NARROW, BrandLogo, ResponsiveButton, brand_logo_path, wrap_label  # noqa: E402
from core.domain.security import reset_actor_context  # noqa: E402
from core.i18n import normalize as normalize_locale  # noqa: E402
from core.i18n import t as tr  # noqa: E402
from core.paths import data_path  # noqa: E402
from core.repositories.database import Database  # noqa: E402
from core.services import (  # noqa: E402
    AuditService,
    AuthService,
    AutomationService,
    CatalogService,
    ContractService,
    CrmService,
    CustomFieldService,
    DashboardService,
    DocumentService,
    FinanceService,
    ImportExportService,
    LibraryService,
    OrganizationService,
    PriceTableService,
    ProjectService,
    ProposalService,
    PurchaseService,
    SalesService,
    SupportService,
)

APP_NAME = "Korvetlia Community"
NAV_GROUPS = (
    ("Visão geral", ("dashboard",)),
    ("Relacionamento", ("crm", "opportunities", "commercial", "support", "activities", "contracts", "projects")),
    ("Operação", ("products", "sales", "purchases", "purchasing", "inventory", "warehouses")),
    ("Financeiro", ("finance", "accounts", "statement", "finance_adv", "reports", "calculators")),
    ("Biblioteca", ("templates", "kits")),
    ("Sistema", ("admin", "documents", "export", "settings")),
)
NAV_IDS = tuple(screen_id for _group, ids in NAV_GROUPS for screen_id in ids)


def default_db_path() -> Path:
    import os

    env = os.environ.get("KORVETLIA_DB")
    if env:
        return Path(env)
    try:
        from kivy.utils import platform

        if platform == "android":
            try:
                from android.storage import app_storage_path

                return Path(app_storage_path()) / "korvetlia.db"
            except Exception:  # nosec B110
                pass  # cai para o caminho padrão por sistema
    except Exception:  # nosec B110
        pass
    from core.paths import default_db_path as system_db_path

    return system_db_path()


def is_desktop() -> bool:
    """True em Linux/Windows/macOS; False em Android/iOS (onde a janela é a tela)."""
    try:
        from kivy.utils import platform

        return platform in ("linux", "win", "macosx")
    except Exception:
        return True


def app_icon_path() -> Path | None:
    return data_path("assets", "brand", "optimized", "icon-512.png")


def sidebar_logo_path() -> Path | None:
    return data_path("assets", "brand", "optimized", "logo-sem-tipografia.png")


class KorvetliaApp(App):
    title = APP_NAME
    icon = str(app_icon_path()) if app_icon_path() else ""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.current_screen_id = "dashboard"
        self.nav_collapsed = False
        self._initialized = False
        self._session_token = None
        self._ctx_tokens = None
        self._current_user = None
        self._root_container = None
        self._login_notice = ""

    def _init_services(self):
        if self._initialized:
            return
        self._initialized = True
        self.db_path = default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db = Database(self.db_path)
        self.default_export_dir = self.db_path.parent / "exports"
        finance = FinanceService(self.db)
        catalog = CatalogService(self.db)
        auth = AuthService(self.db)
        from types import SimpleNamespace

        self.services = SimpleNamespace(
            auth=auth,
            organization=OrganizationService(self.db),
            audit=AuditService(self.db),
            crm=CrmService(self.db),
            catalog=catalog,
            finance=finance,
            sales=SalesService(self.db, catalog, finance=finance),
            dashboard=DashboardService(self.db, finance),
            library=LibraryService(self.db),
            import_export=ImportExportService(self.db),
            contracts=ContractService(self.db),
            projects=ProjectService(self.db),
            purchases=PurchaseService(self.db, catalog, finance=finance),
            price_tables=PriceTableService(self.db),
            proposals=ProposalService(self.db, SalesService(self.db, catalog, finance=finance), PriceTableService(self.db)),
            documents=DocumentService(self.db),
            custom_fields=CustomFieldService(self.db),
            support=SupportService(self.db),
            automation=AutomationService(self.db),
        )
        self.theme_name = self.db.get_setting("theme", "light") or "light"
        self.locale_name = normalize_locale(self.db.get_setting("locale", "pt-BR"))

    def apply_locale(self, locale: str):
        # Produto inicial exclusivamente pt-BR: qualquer valor resolve para pt-BR.
        self.locale_name = normalize_locale(locale)
        self.db.set_setting("locale", self.locale_name)

    def apply_theme(self, name: str):
        """Troca o tema substituindo o shell dentro da raiz estável do Kivy.

        Reatribuir App.root não remove a árvore antiga da janela (o Kivy só
        adiciona a raiz em _run_prepare): por isso a raiz é um contêiner fixo
        cujo filho é trocado aqui.
        """
        self.theme_name = name
        self.db.set_setting("theme", name)
        set_current_theme(name)
        if Window is not None:  # em execução headless (CI/mock) não existe janela
            Window.clearcolor = CURRENT["bg"]
        self._refresh_root()

    def on_start(self):
        self._init_services()
        if Window is None:
            return
        # Teclado virtual (Android/iOS): mantém o campo focado visível.
        try:
            Window.softinput_mode = "below_target"
        except Exception:  # nosec B110
            pass
        if is_desktop():  # limites de tamanho e relayout ao restaurar só no desktop
            # Chama o storage diretamente: definir as propriedades uma a uma
            # dispara o aviso "Both Window.minimum_width and ... must be bigger than 0".
            try:
                Window._win.set_minimum_size(int(dp(640)), int(dp(480)))
            except Exception:
                try:
                    Window.minimum_height = dp(480)
                    Window.minimum_width = dp(640)
                except Exception:  # nosec B110
                    pass
            Window.bind(on_restore=self.on_restore)
        Window.bind(on_key_down=self.on_key_down)

    def on_key_down(self, window, key, scancode, codepoint, modifier):
        """Atalhos de teclado e botão voltar do Android.

        Esc/voltar: fecha popup -> volta ao painel -> sai (somente mobile).
        Ctrl+Q: sai no desktop; F11: alterna tela cheia.
        """
        from kivy.uix.popup import Popup

        if key == 27:  # Esc / botão voltar
            popups = [w for w in window.children if isinstance(w, Popup)]
            if popups:
                popups[0].dismiss()
                return True
            if not is_desktop() and getattr(self.root, "shell", None) is not None:
                if self.current_screen_id != "dashboard":
                    self.root.shell.show("dashboard")
                    return True
                self.stop()
                return True
        if is_desktop() and key == 113 and "ctrl" in modifier:  # Ctrl+Q
            self.stop()
            return True
        if is_desktop() and key == 292:  # F11
            window.fullscreen = not window.fullscreen
            return True
        return False

    def on_restore(self, *_a):
        # Após minimizar/restaurar, força um novo layout (alguns backends SDL2
        # entregam o tamanho antigo e deixam a árvore com geometria defasada).
        if self.root is not None:
            self.root.do_layout()
            shell = getattr(self.root, "shell", None)
            if shell is not None:
                shell.apply_layout()

    def _make_screen(self, screen_id: str):
        factories = {
            "dashboard": lambda: DashboardScreen(self),
            "crm": lambda: build_party_screen(self),
            "opportunities": lambda: OpportunitiesScreen(self),
            "commercial": lambda: CommercialScreen(self),
            "support": lambda: SupportAutomationScreen(self),
            "products": lambda: build_product_screen(self),
            "sales": lambda: SalesScreen(self),
            "purchases": lambda: PurchasesScreen(self),
            "purchasing": lambda: PurchaseAdvancedScreen(self),
            "warehouses": lambda: WarehousesScreen(self),
            "finance": lambda: build_finance_screen(self),
            "accounts": lambda: AccountsScreen(self),
            "activities": lambda: ActivitiesScreen(self),
            "contracts": lambda: ContractsScreen(self),
            "projects": lambda: ProjectsScreen(self),
            "inventory": lambda: InventoryScreen(self),
            "statement": lambda: StatementScreen(self),
            "finance_adv": lambda: FinanceAdvancedScreen(self),
            "reports": lambda: ReportsScreen(self),
            "documents": lambda: DocumentsScreen(self),
            "admin": lambda: AdminScreen(self),
            "calculators": lambda: CalculatorScreen(self),
            "templates": lambda: LibraryScreen(self, "templates", "Biblioteca de Templates"),
            "kits": lambda: LibraryScreen(self, "kits", "Biblioteca de Kits Operacionais"),
            "export": lambda: ExportScreen(self),
            "settings": lambda: SettingsScreen(self),
        }
        return factories[screen_id]()

    def build(self):
        self._init_services()
        set_current_theme(self.theme_name)
        if Window is not None:  # headless (CI/mock) não tem janela
            Window.clearcolor = CURRENT["bg"]
        root = BoxLayout(orientation="horizontal", spacing=0)
        self._root_container = root
        self._mount_root(root)
        return root

    # -- sessão e autenticação local -------------------------------------------
    def _needs_login(self) -> bool:
        return bool(self.services.auth.has_users() and not self._current_user)

    def _needs_password_change(self) -> bool:
        return bool(self._current_user and self._current_user.get("must_change_password"))

    def _mount_root(self, container):
        container.clear_widgets()
        if self._needs_login():
            container.add_widget(LoginScreen(self))
            container.shell = None
            return
        if self._needs_password_change():
            container.add_widget(ChangePasswordScreen(self))
            container.shell = None
            return
        shell = Shell(self)
        container.add_widget(shell)
        container.shell = shell
        shell.show(self.current_screen_id)

    def _refresh_root(self):
        container = self.root or self._root_container
        if container is not None:
            self._mount_root(container)

    def login_with_credentials(self, username: str, password: str):
        result = self.services.auth.login(username, password)
        token = result["token"]
        tokens, user = self.services.auth.activate_session(token)
        self._session_token = token
        self._ctx_tokens = tokens
        self._current_user = user
        self.current_screen_id = "dashboard"
        self._refresh_root()
        return user

    def logout(self):
        token = self._session_token
        if token:
            try:
                self.services.auth.logout(token)
            except Exception:  # nosec B110
                pass
        if self._ctx_tokens is not None:
            reset_actor_context(self._ctx_tokens)
            self._ctx_tokens = None
        self._session_token = None
        self._current_user = None
        self.current_screen_id = "dashboard"
        self._refresh_root()

    def change_required_password(self, current_password: str, new_password: str):
        if not self._current_user:
            raise ValueError("sessão não autenticada")
        self.services.auth.change_password(self._current_user["id"], current_password, new_password)
        if self._ctx_tokens is not None:
            reset_actor_context(self._ctx_tokens)
            self._ctx_tokens = None
        self._session_token = None
        self._current_user = None
        self._login_notice = "Senha alterada com sucesso. Entre novamente com a nova senha."
        self.current_screen_id = "dashboard"
        self._refresh_root()

    def show_login(self):
        if self._ctx_tokens is not None:
            reset_actor_context(self._ctx_tokens)
            self._ctx_tokens = None
        self._session_token = None
        self._current_user = None
        self._refresh_root()

    def switch_company(self, company_id: str):
        if not self._session_token:
            raise ValueError("sessão não autenticada")
        target = self.services.auth.switch_company(self._session_token, company_id)
        if self._ctx_tokens is not None:
            reset_actor_context(self._ctx_tokens)
        tokens, user = self.services.auth.activate_session(self._session_token)
        self._ctx_tokens = tokens
        self._current_user = user
        self.current_screen_id = "admin"
        self._refresh_root()
        return target


class Shell(BoxLayout):
    """Layout principal responsivo (barra lateral + área de conteúdo)."""

    def __init__(self, app: KorvetliaApp, **kw):
        super().__init__(orientation="horizontal", spacing=0, **kw)
        self.app = app
        self.screens: dict[str, object] = {}
        self.nav_buttons: dict[str, Button] = {}

        self.sidebar = self._build_sidebar()
        self.add_widget(self.sidebar)

        right = BoxLayout(orientation="vertical", spacing=0)
        self.topbar = self._build_topbar()
        right.add_widget(self.topbar)
        self.screen_area = BoxLayout(orientation="vertical")
        right.add_widget(self.screen_area)
        self.add_widget(right)

        self.bind(size=self._on_size)
        self._on_size()

    # -- barra lateral -------------------------------------------------------
    def _build_sidebar(self) -> ScrollView:
        scroll = ScrollView(size_hint_x=None, width=dp(232), bar_width=dp(6))
        content = BoxLayout(orientation="vertical", spacing=dp(4), padding=(dp(10), dp(10)), size_hint_y=None)
        if brand_logo_path() is not None:
            content.add_widget(BrandLogo(height=dp(96)))
        else:  # fallback quando o asset não está disponível
            content.add_widget(Label(text="K", font_size=sp(44), bold=True, color=PRIMARY, size_hint_y=None, height=dp(56)))
            brand = wrap_label("Korvetlia\nCommunity", bold=True, size=sp(16), color=CURRENT["text"])
            brand.halign = "center"
            content.add_widget(brand)
        for group, ids in NAV_GROUPS:
            content.add_widget(wrap_label(group.upper(), size=sp(10), color=CURRENT["muted"]))
            for screen_id in ids:
                btn = ResponsiveButton(
                    tr(f"nav.{screen_id}", self.app.locale_name),
                    on_press=lambda _b, n=screen_id: self.show(n),
                    compact=True,
                    size_hint_x=1,
                )
                btn.halign = "left"
                self.nav_buttons[screen_id] = btn
                content.add_widget(btn)
        content.add_widget(wrap_label(tr("app.tagline", self.app.locale_name), size=sp(11), color=CURRENT["muted"]))
        scroll.add_widget(content)

        def _sync_height(*_a):
            content.height = max(content.minimum_height, scroll.height)

        content.bind(minimum_height=_sync_height)
        scroll.bind(height=_sync_height)
        self.sidebar_content = content
        return scroll

    # -- barra superior ------------------------------------------------------
    def _build_topbar(self) -> BoxLayout:
        bar = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8), padding=(dp(8), dp(4)))
        self.menu_btn = ResponsiveButton("☰", on_press=lambda *_: self.toggle_nav(), compact=True, size_hint_x=None, width=dp(44))
        bar.add_widget(self.menu_btn)
        self.title_lab = wrap_label("", bold=True, size=sp(13), color=CURRENT["muted"])
        bar.add_widget(self.title_lab)
        theme_btn = ResponsiveButton("◐ Tema", on_press=lambda *_: self._toggle_theme(), compact=True, size_hint_x=None, width=dp(84))
        bar.add_widget(theme_btn)
        return bar

    def _toggle_theme(self):
        self.app.apply_theme("dark" if self.app.theme_name != "dark" else "light")

    # -- responsividade ------------------------------------------------------
    def _on_size(self, *_a):
        self.apply_layout()

    def apply_layout(self):
        width = max(self.width, 0)
        narrow = width < NARROW
        self.app._narrow = narrow
        if narrow or self.app.nav_collapsed:
            self.sidebar.width = 0
            self.sidebar.opacity = 0
            self.sidebar.disabled = True
        else:
            self.sidebar.width = dp(210) if width < MEDIUM else dp(232)
            self.sidebar.opacity = 1
            self.sidebar.disabled = False
        self.menu_btn.text = "☰"

    def toggle_nav(self):
        if getattr(self.app, "_narrow", False):
            self._open_nav_popup()
        else:
            self.app.nav_collapsed = not self.app.nav_collapsed
            self.apply_layout()

    def _open_nav_popup(self):
        box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        popup = Popup(title="Navegação", size_hint=(0.92, 0.92))
        scroll = ScrollView()
        for group, ids in NAV_GROUPS:
            box.add_widget(wrap_label(group.upper(), size=sp(10), color=CURRENT["muted"]))
            for screen_id in ids:
                btn = ResponsiveButton(
                    tr(f"nav.{screen_id}", self.app.locale_name),
                    on_press=lambda _b, n=screen_id, p=popup: (self.show(n), p.dismiss()),
                    compact=True,
                )
                box.add_widget(btn)
        scroll.add_widget(box)
        popup.content = scroll
        popup.open()

    # -- telas ---------------------------------------------------------------
    def show(self, screen_id: str):
        if screen_id not in NAV_IDS:
            return
        self.app.current_screen_id = screen_id
        screen = self.screens.get(screen_id)
        if screen is None:
            try:
                screen = self.app._make_screen(screen_id)
            except Exception as exc:
                screen = BoxLayout(orientation="vertical", padding=dp(12))
                screen.add_widget(wrap_label(f"Não foi possível abrir esta tela: {exc}", color=CURRENT["text"]))
            self.screens[screen_id] = screen
        self.screen_area.clear_widgets()
        self.screen_area.add_widget(screen)
        self.title_lab.text = tr(f"nav.{screen_id}", self.app.locale_name)
        for sid, btn in self.nav_buttons.items():
            active = sid == screen_id
            btn.background_color = CURRENT["primary_fill"] if active else CURRENT["surface_alt"]
            btn.color = (1, 1, 1, 1) if active else CURRENT["text"]
        on_show = getattr(screen, "on_show", None)
        if callable(on_show):
            on_show()


def app_version() -> str:
    try:
        from importlib.metadata import version

        return version("korvetlia-community")
    except Exception:
        return ""


def _configure_window():
    """Tamanho inicial confortável em desktop, sempre dentro da tela."""
    if Window is None or not is_desktop():
        return
    try:
        screen_w, screen_h = Window.system_size
        width = int(min(dp(1180), max(dp(640), screen_w - dp(80))))
        height = int(min(dp(760), max(dp(480), screen_h - dp(120))))
        Window.size = (width, height)
    except Exception:  # nosec B110
        pass


def main():
    _configure_window()
    app = KorvetliaApp()
    v = app_version()
    if v:
        app.title = f"{APP_NAME} {v}"
    app.run()


if __name__ == "__main__":
    main()
